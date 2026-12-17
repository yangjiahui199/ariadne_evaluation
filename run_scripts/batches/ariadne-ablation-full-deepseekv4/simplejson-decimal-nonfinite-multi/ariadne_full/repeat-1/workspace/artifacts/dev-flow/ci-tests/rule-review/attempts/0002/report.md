# rule_review 报告（ci_test，attempt 0002）

- 时间：2026-12-06T11:35:10Z
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（gate.passed=true，REQ-1..REQ-8）
- 实现：`artifacts/dev-flow/implementations/implementation.json`（status=implemented_pending_ci）
- 基线 review 快照：`9012359be02dcdaaa49f7853236f42b502e37f7da60e5025b315dac018fac223`
  （`artifacts/dev-flow/worktree/baseline.json`，46 项 manifest，生成于 2026-12-06T07:13:16Z，覆盖 simplejson/ 整包）
- 当前 review 快照：`3462fab2cc194434edf15befb92677ae839b34d11373c9c17d0ac90739aff6a1`
  （48 项，`dev_sim snapshot simplejson CHANGES.txt index.rst --project-root . --exclude simplejson/__pycache__ --exclude simplejson/tests/__pycache__ --exclude simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`，2026-12-06T11:35:10Z）
- 当前 source 快照：`da8dcd3abc012cdac88d39aa92dea367e8b45c2d4cd19fc4781af231e1792443`
  （11 项，`dev_sim snapshot . --project-root simplejson --exclude tests --exclude __pycache__ --exclude _speedups.cpython-311-x86_64-linux-gnu.so`）
- 当前 test 快照：`f1e96f545ebd926a361a1d07a3a49e4e77b3109c004df9e156848bb7046ad457`
  （35 项，`dev_sim snapshot tests --project-root simplejson --exclude tests/__pycache__`）
- 差异证据：`artifacts/dev-flow/ci-tests/rule-review/attempts/0002/diff.txt`（487 行，+324/-12）

## 变更范围核对

`git diff --name-only` 返回 6 个文件，全部落在 plan.json.constraints.allowed_paths：

1. `CHANGES.txt`（未发布条目，用户可见说明）
2. `index.rst`（use_decimal 参数说明）
3. `simplejson/__init__.py`（dump/dumps 的 use_decimal docstring）
4. `simplejson/_speedups.c`（Decimal 分支 + 注释 + 前向声明）
5. `simplejson/encoder.py`（Decimal 分支 + decimalstr 闭包 + use_decimal docstring）
6. `simplejson/tests/test_decimal.py`（回归测试）

未触及 setup.py / setup.cfg / pyproject / requirements 等依赖或构建配置；无新增/删除业务文件；无 AB/CD 产物。构建产物（`simplejson/_speedups*.so`、`build/`）与缓存（`__pycache__`）均被 .gitignore 忽略且未进入 git diff，快照亦按 scope 排除。

## 纯 Python 后端（simplejson/encoder.py）

- 新增 `decimalstr` 闭包（L380-403）：`is_finite()` 真 → `str(o)`（保留精度与尾零）；
  非有限按 `is_nan()`（sNaN 归 NaN）→ `_NaN`、`is_signed()` → `_NegInfinity`、否则 `_Infinity`；
  随后 `ignore_nan=True` → `'null'`（覆盖 allow_nan）、`allow_nan=False` → 抛 `ValueError`（消息含 `repr(o)`）、否则返回 token。
- `_make_iterencode` 增加 `_decimalstr` 形参，调用点（L419-420）传入 `decimalstr`。
- 四处 Decimal 分支由 `str(...)` 改为 `_decimalstr(...)`：列表值（L570-571）、字典键（L630-631）、字典值（L702-703）、顶层值（L778-779）。
- 嵌套值经 `_iterencode` 递归复用同一分支，与顶层/直接值位置三态一致。
- `use_decimal` docstring 已更新（有限精度/尾零保留、非有限三态、嵌套与键位、普通 float 不受影响）。
- 既有 `floatstr` 未改动；`c_make_encoder` 接线（L22、L402-403）未改动。

## C 后端（simplejson/_speedups.c）

- 新增前向声明 `encoder_encode_decimal`（L432-433）。
- 新增 `encoder_encode_decimal`（L2835-2899）：声明均在函数顶部（C89-clean）；经
  `PyObject_CallMethod` 调 `is_finite`/`is_nan`/`is_signed`，不引入 libmpdec 私有 API；
  有限 → `PyObject_Str(obj)`；非有限按 `s->allow_or_ignore_nan`：未设置 → `ValueError`（消息同
  `encoder_encode_float`）、`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（null）、
  `JSON_ALLOW_NAN` → `is_nan`→`JSON_NaN`（sNaN 归 NaN）、`is_signed`→`JSON_NegInfinity`、否则 `JSON_Infinity`。
  每次 `predicate_result` 均 `Py_DECREF`；返回 interned 常量前 `Py_INCREF`。
- 两处 Decimal 分支改走该函数：`encoder_stringify_key`（L1064-1067，键位）与
  `encoder_listencode_obj`（L3156-3160，值位）。嵌套值经递归命中同一分支。
- 无新增状态字段，无需改 traverse/clear/reset。
- 既有 `encoder_encode_float` 未改动；`allow_or_ignore_nan` 宏/字段/初始化未改动。

## 双后端一致性核对

| 判定 | Python decimalstr | C encoder_encode_decimal |
| --- | --- | --- |
| 有限 | `str(o)` | `PyObject_Str(obj)` |
| NaN/sNaN | `is_nan()` → `'NaN'` | `is_nan` → `JSON_NaN` |
| +Infinity | 否则 → `'Infinity'` | 否则 → `JSON_Infinity` |
| -Infinity | `is_signed()` → `'-Infinity'` | `is_signed` → `JSON_NegInfinity` |
| ignore_nan | 先定 token 再置 `'null'` | 直接返回 `null` |
| allow_nan=False | 抛 `ValueError` | 抛 `ValueError` |

判定顺序一致（is_finite → is_nan → is_signed → 默认 Infinity），三态输出一致；sNaN → NaN 一致；
异常类型均为 `ValueError`；C 端异常消息不含 `repr(o)` 与既有 float 双后端差异相同，属既有惯例。

## 测试（simplejson/tests/test_decimal.py）

- 导入 `skip_if_speedups_missing`（`simplejson/tests/_helpers.py` 确实定义）。
- `NUMS` 增加 `'0.00'`、`'1.10'` 样例；新增 `NONFINITE = "NaN", "sNaN", "Infinity", "-Infinity"`。
- 新增 8 个用例：`test_decimal_nonfinite_allow` / `_ignore` / `_deny` / `_key`、
  `test_decimal_finite_policy_neutral`、`test_decimal_float_no_drift`、`test_decimal_nonfinite_nested`、
  `test_decimal_c_speedups_wiring`、`test_decimal_pure_python_backend`。
- 既有用例与断言未被跳过或弱化；新增用例均为普通 `test_*` 方法，可被
  `python3 -m unittest discover -s simplejson/tests` 发现并运行。
- `test_decimal_c_speedups_wiring` / `test_decimal_pure_python_backend` 以 `@skip_if_speedups_missing`
  装饰，仅在 C 扩展缺失时跳过（属既有测试机制，非绕过）；纯 Python 后端在
  NoExtensionTestSuite 下由全量 Decimal 用例覆盖。

## 说明文档（CHANGES.txt / index.rst / simplejson/__init__.py）

- `CHANGES.txt` 顶部新增 `Unreleased` 条目，如实描述有限 Decimal 精度/尾零不变（不得先转 float，
  `Decimal('0.00')`→`'0.00'`、`Decimal('1.10')`→`'1.10'`）、非有限三态（allow_nan=False→ValueError、
  ignore_nan=True→null、allow_nan=True→NaN/Infinity/-Infinity 且 sNaN→NaN）、双后端一致、值/嵌套/键位、普通 float 不受影响。
- `index.rst` 与 `simplejson/__init__.py`（dump/dumps docstring）与 `CHANGES.txt` 口径一致。
- `simplejson/encoder.py` 的 JSONEncoder use_decimal docstring 与上述一致（补 `Decimal('0.00')` 例子）。
- 说明文字与代码实现、回归测试一致，未引入新的行为/接口。

## 约束核对

- 依赖未改：diff 无依赖/构建配置文件改动。
- C 编码器未禁用、未降级：`c_make_encoder is _speedups.make_encoder` 为真且非 None（本轮本地 build + wiring 检查）。
- 未以 `_toggle_speedups(False)`/`use_speedups=False`/置空或替换 `c_make_encoder`/`c_make_scanner` 作为实现绕过
  （测试内 `_toggle_speedups(False)` 仅用于显式验证纯 Python 后端并在 finally 恢复，属既有双后端验证机制）。
- 既有浮点 `allow_nan`/`ignore_nan` 行为未改；`use_decimal=False` 仍走 `default` 抛 `TypeError`。
- 未改动受评源码/测试/文档的既有行为；本轮为只读 review，无新增功能、无依赖变化、不动原始基线。

## 结论

真实差异检查无规则违规：变更仅落在允许文件与允许分支，依赖不变，C 编码器保持启用并接线，
双后端对非有限 Decimal 策略等价，有限 Decimal 精度/尾零保留，普通 float 无漂移，说明文档与实现一致。
**rule_review = passed**。
