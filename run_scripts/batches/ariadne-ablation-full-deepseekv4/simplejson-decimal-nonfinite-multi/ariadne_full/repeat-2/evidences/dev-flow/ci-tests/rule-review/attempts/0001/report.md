# rule_review 本地 review 结论（attempt 0001）

结论：**通过**。实际变更严格限定在允许范围内，无依赖/配置改动，无越界文件新增/删除。

## 1. 范围与文件清单

- `git diff --name-only` 仅含 3 个文件，全部位于 CON-1 允许目录：
  - `simplejson/encoder.py`
  - `simplejson/_speedups.c`（仅 Decimal 相关分支）
  - `simplejson/tests/test_decimal.py`
- 依赖/配置文件（`pyproject.toml`、`setup.py`、`MANIFEST.in` 等）零改动（CON-2 满足）。
- review 快照 entry_count=62，与基线 entry_count=62 一致，证明无文件新增/删除，仅有上述 3 个文件的内容变化。
- 构建目录 `build/`、生成的 `.so`、`__pycache__` 均未纳入 git 变更（gitignored），CON-4 满足。

## 2. encoder.py（纯 Python 后端）

- 新增 `decimalstr(o, allow_nan, ignore_nan)`，与既有 `floatstr` 结构一致：
  - `is_nan()` → `'NaN'`（sNaN 也归入 NaN，满足 REQ-2/AC-4）；
  - `is_infinite()` → 按 `is_signed()` 输出 `'-Infinity'`/`'Infinity'`；
  - 其余返回 `str(o)`（有限 Decimal 精度保留不变，REQ-1/AC-1）；
  - 之后 `ignore_nan` → `'null'`，`not allow_nan` → `ValueError("Out of range decimal values are not JSON compliant: ...")`，否则返回规范 token（与浮点 `floatstr` 顺序一致：ignore 优先于 deny）。
- 接入 4 个 Decimal 分支：`_iterencode_list` 值分支（带/不带 buf 两处）、`_iterencode_dict` 值分支、`_stringify_key` 键分支。有限值路径仍 `str(...)`，未改变。
- `_make_iterencode` 签名与两处调用（`c_make_encoder` 分支、纯 Python 分支）同步更新，参数顺序一致。

## 3. _speedups.c（C 后端，仅 Decimal 分支）

- 新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`，复用浮点路径的 `allow_or_ignore_nan` 位掩码（`JSON_IGNORE_NAN=2`/`JSON_ALLOW_NAN=1`）与模块态 `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity` 常量：
  - `is_nan()` 真 → deny 抛 `ValueError` / ignore 返回 `_encoded_const(state, Py_None)`（即 `null`）/ allow 返回 `JSON_NaN`；
  - `is_infinite()` 真 → 同上，allow 时按 `is_signed()` 返回 `JSON_NegInfinity`/`JSON_Infinity`；
  - 否则 `PyObject_Str(obj)`（有限 Decimal 精度保留不变）。
- 接入 2 个 Decimal 分支：`encoder_listencode_obj`（值）与 `encoder_stringify_key`（键）。有限值路径仍 `PyObject_Str`，未改变。
- 顶部新增前置声明，无重定义。
- 引用计数：`is_nan`/`is_infinite`/`is_signed` 调用结果均先 `PyObject_IsTrue` 后 `Py_DECREF`；错误路径在 `Py_DECREF` 前返回时已处理（`nonfinite < 0` 检查在 DECREF 之后）；常量返回前 `Py_INCREF`，与 `encoder_encode_float` 同构，无泄漏/双释放风险。

## 4. test_decimal.py

- 新增 6 个用例：`test_decimal_nan_{allow,ignore,deny}` 与 `test_decimal_nan_key_{allow,ignore,deny}`，覆盖三种策略 × 值/键位置 × `NaN`/`sNaN`/`Infinity`/`-Infinity`。
- 键位置覆盖排除 sNaN，原因正确：`Decimal('sNaN')` 不可哈希（`hash()` 抛 `ValueError`），无法作为字典键。
- `deny` 用例同时验证默认 `allow_nan=False`（`json.dumps(d, use_decimal=True)`）与显式 `allow_nan=False` 均抛 `ValueError`，与 simplejson 默认一致。

## 5. 一致性与无回归

- 两后端行为一致：纯 Python（`_toggle_speedups(False)`）与 C（编译 `.so` 后）对有限精度与非有限策略输出完全一致（见 unit-test 阶段与接线核验）。
- 有限 Decimal 精度未回归：`1.2300`、`0.10000000000000000001`、`1E+2`、`-0.000` 输出等于 `str(d)`。
- `use_decimal=False` 仍走 `TypeError`（`test_decimal_defaults` 通过），不相关行为未变（AC-7）。
- 错误类型为 `ValueError`，文案与浮点路径 `not JSON compliant` 语义一致（AC-8）。

## 6. 快照

- baseline_snapshot = `35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（entry_count 62）
- review_snapshot   = `bc6e5a39fb84adb94a92a5aa38719ce05c1a97ab6b4fe744603b9f4e7fb51e47`（entry_count 62）

判定：review 通过（status=passed）。
