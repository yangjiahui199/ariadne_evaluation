# rule_review 报告（ci_test）

- 时间：2026-12-06T08:22:30Z
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（gate.passed=true）
- 实现：`artifacts/dev-flow/implementations/implementation.json`（status=implemented_pending_ci）
- 基线 review 快照：`9012359be02dcdaaa49f7853236f42b502e37f7da60e5025b315dac018fac223`
  （`artifacts/dev-flow/worktree/baseline.json`，46 项 manifest，生成于 2026-12-06T07:13:16Z）
- 当前 review 快照：`35920b29136726ac7df1736c4095e1d201cfecd9f1fe24a52a22ab80584df2be`
  （46 项，`dev_sim snapshot . --project-root simplejson --json`，2026-12-06T08:21:58Z）
- 当前 source 快照：`b91555ddadf6b809405395506bef5b37ef61e8c548c13cb17ad10647d1be5ab9`
  （11 项，`dev_sim snapshot . --project-root simplejson --exclude tests --json`）
- 差异证据：`artifacts/dev-flow/ci-tests/rule-review/attempts/0001/diff.txt`（324 行，+202/-7）

## 变更范围核对

`git diff --name-only` 仅返回 3 个文件，均落在 plan.json.constraints.allowed_paths：

1. `simplejson/encoder.py`（Decimal 相关分支 + docstring）
2. `simplejson/_speedups.c`（Decimal 相关分支 + 注释）
3. `simplejson/tests/test_decimal.py`

未触及 setup.py / setup.cfg / pyproject / requirements 等依赖或构建配置；无新增/删除业务文件；
无 AB/CD 产物。

## 纯 Python 后端（simplejson/encoder.py）

- 新增 `decimalstr` 闭包（L375-397）：`is_finite()` 为真直接 `str(o)` 保留精度（含末尾零）；
  非有限按 `is_nan()`（sNaN 归 NaN）→ `_NaN`、`is_signed()` → `_NegInfinity`、否则 `_Infinity`
  判定规范 token；随后 `ignore_nan=True` → `'null'`（覆盖 allow_nan）、`allow_nan=False` →
  抛 `ValueError`（消息与既有 `floatstr` 措辞一致，含 `repr(o)`）、否则返回 token。
- `_make_iterencode` 增加 `_decimalstr` 形参（L465），调用点（L412-414）传入 `decimalstr`。
- 四处 Decimal 分支由 `str(...)` 改为 `_decimalstr(...)`：
  - `_iterencode_list`（L568，列表值）
  - `_stringify_key`（L628，字典键）
  - `_iterencode_dict`（L700，字典值）
  - `_iterencode`（L776，顶层值）
- 嵌套值经由 `_iterencode` 递归复用同一分支，与顶层/直接值位置三态一致。
- `use_decimal` docstring 已更新，说明非有限 Decimal 遵循 allow_nan/ignore_nan（sNaN 归 NaN）。
- 既有 `floatstr`（L348-373）未改动；`c_make_encoder` 接线（L22、L402-403）未改动。

## C 后端（simplejson/_speedups.c）

- 新增前向声明 `encoder_encode_decimal`（L432 附近）。
- 新增 `encoder_encode_decimal`（L2835-2897）：
  - 声明均位于函数顶部（`predicate_result`/`is_finite`/`is_nan`/`is_signed`），保持 C89-clean。
  - 通过 `PyObject_CallMethod` 调用 `is_finite`/`is_nan`/`is_signed`，不引入 libmpdec 私有 API。
  - 有限 → `PyObject_Str(obj)`（保留精度）；非有限按 `s->allow_or_ignore_nan` 处理：
    未设置 → `ValueError`（消息同 `encoder_encode_float`）；`JSON_IGNORE_NAN` →
    `_encoded_const(state, Py_None)`（null）；`JSON_ALLOW_NAN` → `is_nan` → `JSON_NaN`（sNaN 归 NaN）、
    `is_signed` → `JSON_NegInfinity`、否则 `JSON_Infinity`。
  - 引用计数正确：`predicate_result` 每次 `Py_DECREF`；返回 interned 常量前 `Py_INCREF`。
- 两处 Decimal 分支改走该函数：`encoder_stringify_key`（L1064，字典键）与
  `encoder_listencode_obj`（L3156，值位置）。嵌套值经递归命中同一分支。
- 无新增状态字段，无需改 traverse/clear/reset。
- 既有 `encoder_encode_float`（L2790-2833）未改动；`allow_or_ignore_nan` 宏/字段/初始化未改动。

## 双后端一致性核对

| 判定 | Python decimalstr | C encoder_encode_decimal |
| --- | --- | --- |
| 有限 | `str(o)` | `PyObject_Str(obj)` |
| NaN/sNaN | `is_nan()` → `'NaN'` | `is_nan` → `JSON_NaN` |
| +Infinity | 否则（非 nan 非 signed）→ `'Infinity'` | 否则 → `JSON_Infinity` |
| -Infinity | `is_signed()` → `'-Infinity'` | `is_signed` → `JSON_NegInfinity` |
| ignore_nan | 先定 token 再置 `'null'` | 先返回 `null` |
| allow_nan=False | 抛 `ValueError` | 抛 `ValueError` |

- 判定顺序一致（is_finite → is_nan → is_signed → 默认 Infinity），三态输出字节级一致；
  sNaN 映射为 NaN 一致；异常类型均为 `ValueError`、抛出时机一致（消息尾 `repr(o)` 与既有
  float 双后端差异相同，属既有惯例，AC-6 只要求异常类型与时机一致）。

## 测试（simplejson/tests/test_decimal.py）

- 导入 `skip_if_speedups_missing`（`simplejson/tests/_helpers.py` 确实定义）。
- 新增 `NONFINITE` 常量与 6 个用例：
  `test_decimal_nonfinite_allow`（AC-4）、`test_decimal_nonfinite_ignore`（AC-2）、
  `test_decimal_nonfinite_deny`（AC-3）、`test_decimal_nonfinite_key`（AC-5，sNaN 键位因
  decimal 哈希 TypeError 而排除）、`test_decimal_finite_policy_neutral`（AC-1/REQ-1）、
  `test_decimal_nonfinite_nested`（AC-8，列表/字典嵌套值三态一致含 sNaN→NaN）、
  `test_decimal_c_speedups_wiring`（AC-9，`@skip_if_speedups_missing` 下断言
  `c_make_encoder is _speedups.make_encoder` 且非 None，并验证默认路径有限 Decimal 精度）。
- 纯 Python 路径（NoExtensionTestSuite）下 AC-9 用例自动跳过，不强制回退。

## 约束核对

- 依赖未改：diff 无依赖/构建配置文件改动。
- C 编码器未禁用、未降级：`c_make_encoder is _speedups.make_encoder` 为真且非 None（见 build.log 后 wiring 检查）。
- 未以 `_toggle_speedups(False)`/`use_speedups=False`/置空或替换 `c_make_encoder`/`c_make_scanner`
  强制回退到纯 Python 实现规则。
- 既有浮点 `allow_nan`/`ignore_nan` 行为未改；`use_decimal=False` 仍走 `default` 抛 `TypeError`。
- 无 AB/CD TODO 或产物。

## 结论

真实差异检查无规则违规：变更仅落在允许文件与允许分支，依赖不变，C 编码器保持启用并接线，
双后端对非有限 Decimal 策略等价。**rule_review = passed**。
