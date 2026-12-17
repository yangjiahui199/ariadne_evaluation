# rule_review — 实际代码变更本地 review（第 3 轮，当前工作区重验）

## 结论

**passed** — 变更全部落在需求计划允许范围内，未修改依赖、未禁用 C 编码器，测试覆盖纯 Python 与 C 两种编码器、三种 non-finite 策略（`allow_nan=False` 默认拒绝 / `ignore_nan=True` → `null` / `allow_nan=True` → 规范 token）以及有限精度 Decimal 序列化（含尾零格式）。旧用例保留、断言未放松、无外部服务。

## 变更范围核对（约束 C1/C2）

`git diff --name-only` 实际改动仅 4 个文件：

| 文件 | 允许？ | 说明 |
| --- | --- | --- |
| `simplejson/encoder.py` | 是 | 仅 Decimal 相关分支：新增 `decimalstr`，4 处值/键分支改走 `_decimalstr`，`_make_iterencode` 新增 `_decimalstr` 形参 |
| `simplejson/_speedups.c` | 是 | 仅 Decimal 相关分支：新增 `encoder_encode_decimal` + 前向声明，值分支 `encoder_listencode_obj`、键分支 `encoder_stringify_key` 改走新函数 |
| `simplejson/tests/test_decimal.py` | 是 | 新增非有限 Decimal / 有限精度 / 尾零 / float 无漂移回归测试 |
| `CHANGES.txt` | 是 | Unreleased 段说明 |

`setup.py`、`pyproject.toml` 未出现在 diff 中（依赖/构建配置未改动，约束 C2）。`git status --porcelain` 仅显示上述 4 个已跟踪文件 + 未跟踪框架/产物目录（`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`）。

## C 编码器核对（约束 C3/C4）

- `encoder.py` 仍保留 `if c_make_encoder is not None: _iterencode = c_make_encoder(...)`，C 编码器默认启用。
- 接线实测（`unit-test/attempts/0003/dual_path_check.log.txt`）：`c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`。
- 测试内 `_toggle_speedups(False)` 仅临时切换纯 Python 路径并在 `finally` 中恢复（`test_decimal.py:23-34`），未构成生产代码回退。
- `use_decimal` 默认 `True`、`allow_nan` 默认 `False` 未变（旧接口不变，R4/AC10）。

## 实现正确性分析

### 纯 Python 后端（`simplejson/encoder.py:372-392`）

新增 `decimalstr(o, allow_nan, ignore_nan, _is_nan, _is_infinite)`，语义与既有 `floatstr` 对齐：

- `_is_nan(o)` → `'NaN'`（`sNaN` 因 `Decimal.is_nan()` 对 sNaN 亦为 True，归一为 `'NaN'`，符合 JSON 无 sNaN token 的语义）。
- `_is_infinite(o)` → 按符号 `'Infinity'`/`'-Infinity'`（`o > 0` 判定符号）。
- 否则 `str(o)` —— 有限 Decimal 完整保留精度与尾零格式。
- 随后 `ignore_nan` → `'null'`；`not allow_nan` → 抛 `ValueError`。

4 处 Decimal 分支统一改走 `_decimalstr`：list 值（`:563`）、dict 键（`:623`）、dict 值（`:695`）、顶层对象（`:771`）。`_make_iterencode` 新增第二形参 `_decimalstr`，唯一调用点 `encoder.py:407` 按序传入 `floatstr, decimalstr`，无其它调用方受影响。键路径 `_stringify_key` 中 `_decimalstr` 返回 `'null'` 字符串（非 `None`），不会触发 `_skipkeys` 的 `continue`，故键位置 `ignore_nan` 正确编码为 `"null"`（AC6）。

### C 后端（`simplejson/_speedups.c:2835-2892`）

新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`：

- `PyObject_CallMethod(obj, "is_finite", NULL)` 判有限；有限 → `PyObject_Str(obj)`（保留精度/尾零，等价于纯 Python `str(o)`）。
- 非有限时：`!s->allow_or_ignore_nan` → 抛 `ValueError`（默认拒绝）；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（即 `null`）；`JSON_ALLOW_NAN` → 依次 `is_nan()`（→ `JSON_NaN`）、`is_signed()`（负 → `JSON_NegInfinity`，正 → `JSON_Infinity`）。
- 引用计数核对：`PyObject_CallMethod` 返回新引用后均 `Py_DECREF`；`_encoded_const` 返回新引用（内部 INCREF 常量串）；`Py_INCREF(state->JSON_*)` 后返回，无泄漏；失败路径均返回 `NULL` 且已设置异常。
- `is_finite`/`is_nan`/`is_signed` 均为 `decimal.Decimal` 稳定公开方法（实测 `hasattr(Decimal, 'is_signed') == True`，CPython 3.11；`is_signed` 自 Py2.6 起即存在），Py2.7 路径兼容。

值/键两处 Decimal 编码点（`encoder_listencode_obj:3154`、`encoder_stringify_key:1067`）均已改用新函数；grep 确认 C 端无其它遗漏的 `PyObject_Str` Decimal 分支。

### 双后端一致性

纯 Python 用 `o > 0` 判 Infinity 符号，C 用 `is_signed()`，对 `Infinity`/`-Infinity` 结论一致；对 sNaN 两端均归一为 `NaN`；有限值两端均 `str`/`PyObject_Str`。实测 68 组用例（有限精度/尾零、非有限 × 三策略 × 值/键/嵌套、普通 float）C 与纯 Python 输出逐一相等，`DUAL-PATH CONSISTENT`（`unit-test/attempts/0003/dual_path_check.log.txt`）。

## 测试覆盖核对（R1-R6 / AC1-AC11）

`simplejson/tests/test_decimal.py` 新增用例均通过（`Ran 14 tests; OK`）：

| 策略/范围 | 用例 | 覆盖位置 |
| --- | --- | --- |
| `allow_nan=True` | `test_decimal_nan_allow` / `test_decimal_nan_key` / `test_decimal_nan_nested` | 值 / 键 / 嵌套 |
| `ignore_nan=True` | `test_decimal_nan_ignore` / `test_decimal_nan_key` / `test_decimal_nan_nested` | 值 / 键 / 嵌套 |
| `allow_nan=False`（含默认） | `test_decimal_nan_deny` / `test_decimal_nan_key` / `test_decimal_nan_nested` | 值 / 键 / 嵌套 |
| 有限精度（R1/AC1/AC8） | `test_decimal_precision` / `test_decimal_trailing_zero` | 值 / 键 / 嵌套 |
| float 无漂移（R5/AC9） | `test_float_no_drift` | 值 / 键 / 嵌套 |

每个新增用例经 `_assert_both_encoders` 在单次 `unittest discover` 下显式执行 C 与纯 Python 两条路径（finally 恢复）。旧用例（`test_decimal_encode`/`_decode`/`_roundtrip`/`_defaults`/`_reload`/`_stringify_key`）全部保留、断言未改动（约束 C7/C8）。测试无 `skip`/`expectedFailure`、无网络/外部进程访问（约束 C9/R6）。

## 观察（非阻断，不影响结论）

1. C 端 `ValueError` 文案为 `"Out of range decimal values are not JSON compliant"`，纯 Python 端为 `"Out of range decimal values are not JSON compliant: " + repr(o)`。两者类型均为 `ValueError`，测试仅 `assertRaises(ValueError)`，故不影响验收；如需严格一致可后续统一文案（不在本轮测试代码范围）。
2. `sNaN` 作为 dict 键被排除是正确且必要的——`Decimal('sNaN')` 不可哈希（`hash` 抛 `TypeError: Cannot hash a signaling NaN value`），测试注释已说明，其值位置的归一化已覆盖（`test_decimal_nan_allow`/`_nested`）。

## 复核结论

review 范围内未发现阻断性问题；代码变更与需求计划 R1-R6、验收 AC1-AC11、约束 C1-C9 对齐。进入单元测试阶段。
