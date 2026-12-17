# rule_review 本地 review 结论（attempt 0003）

结论：**通过**。当前候选的实际变更严格限定在允许范围内，无依赖/配置改动，无越界文件新增/删除。本次重验原因：attempt 0002 之后 `simplejson/tests/test_decimal.py` 增补了 3 个有限 Decimal 精度/尾零与普通 float 无漂移用例（REQ-1/REQ-9、AC-12/AC-13），review 范围内容变化，需按当前状态重验。

## 1. 范围与文件清单

- `git diff --name-only HEAD` 仅含 3 个文件，全部位于 CON-1 允许目录：
  - `simplejson/encoder.py`
  - `simplejson/_speedups.c`（仅 Decimal 相关分支）
  - `simplejson/tests/test_decimal.py`
- 用 `dev_sim snapshot --manifest` 对 review scope 与 HEAD 逐文件 sha256 比对，确认仅上述 3 个文件内容变化，无文件新增/删除（entry_count 62 = 基线 62）。
- 依赖/配置文件（`pyproject.toml`、`setup.py`、`MANIFEST.in` 等）零改动（CON-2 满足）。
- 构建目录 `build/`、生成的 `.so`、`__pycache__`、`.coverage` 均已清理，`git status --porcelain` 除上述 3 个修改文件与 `.ariadne/.codex/.trae/artifacts` 外无新增项（构建产物 gitignored），CON-4 满足。

## 2. encoder.py（纯 Python 后端）

- 新增 `decimalstr(o, allow_nan, ignore_nan)`，与既有 `floatstr` 结构一致：
  - `is_nan()` → `'NaN'`（sNaN 也归入 NaN，REQ-2/AC-4）；
  - `is_infinite()` → 按 `is_signed()` 输出 `'-Infinity'`/`'Infinity'`；
  - **其余返回 `str(o)`（有限 Decimal 保留完整精度与已有尾零格式，未经 `float()`，REQ-1/AC-12）**；
  - 之后 `ignore_nan` → `'null'`，`not allow_nan` → `ValueError(...)`，否则返回规范 token（顺序与浮点 `floatstr` 一致）。
- 接入 4 个 Decimal 分支：`_iterencode_list` 值分支（带/不带 buf 两处）、`_iterencode_dict` 值分支、`_stringify_key` 键分支。有限值路径仍 `str(...)`，未改变。
- `_make_iterencode` 签名与两处调用同步更新，参数顺序一致。
- 浮点路径 `floatstr` 未改动（REQ-9/AC-13）。

## 3. _speedups.c（C 后端，仅 Decimal 分支）

- 新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`，复用浮点路径的 `allow_or_ignore_nan` 位掩码与模块态 `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity` 常量：
  - `is_nan()` 真 → deny 抛 `ValueError` / ignore 返回 `null` / allow 返回 `JSON_NaN`；
  - `is_infinite()` 真 → 同上，allow 时按 `is_signed()` 返回 `JSON_NegInfinity`/`JSON_Infinity`；
  - **否则 `PyObject_Str(obj)`（有限 Decimal 保留完整精度与尾零，未经 `float()`，REQ-1/AC-12）**。
- 接入 2 个 Decimal 分支：`encoder_listencode_obj`（值）与 `encoder_stringify_key`（键）。有限值路径仍 `PyObject_Str`，未改变。
- 顶部新增前置声明，无重定义；引用计数与 `encoder_encode_float` 同构，无泄漏/双释放风险。
- 浮点路径 `encoder_encode_float` 未改动（REQ-9/AC-13）。

## 4. test_decimal.py

- 在 attempt 0002 的 15 个非有限 Decimal 用例基础上，本轮增补 3 个有限精度/无漂移用例：
  - `test_decimal_preserves_trailing_zeros`：`Decimal('1.50')` → `'1.50'`，并覆盖 `1.0`/`10.00`/`100.500`/`1.10`/`2.00` 输出等于 `str(d)`（AC-12）；
  - `test_decimal_preserves_precision_nested`：尾零在 list/dict 值位置与 dict 键位置均保留（AC-12）；
  - `test_float_no_drift`：代表性普通 float（有限 `1.5`/`3.1`/`-2.5`/`0.0` 与非有限 inf/-inf/nan）输出与 `floatstr` 既有语义一致（AC-13）。
- 非有限用例仍覆盖三种策略 × 值/键/嵌套位置 × `NaN`/`sNaN`/`Infinity`/`-Infinity`（键位置排除不可哈希的 sNaN）。

## 5. 一致性与无回归

- 两后端行为一致：C（编译 `.so` 后）与纯 Python（`_toggle_speedups(False)`）对 132 组场景（有限 44 + 非有限 80 + float 8）输出 0 处不匹配（见 unit-test 阶段）。
- 有限 Decimal 精度未回归：`1.50`/`1.0`/`10.00`/`100.500`/`1.10`/`2.00`/`0.10000000000000000001`/`1E+2`/`-0.000`/`1234567890.1234567890`/`500` 输出等于 `str(d)`。
- `use_decimal=False` 仍走 `TypeError`，不相关行为未变（AC-7）。
- 错误类型为 `ValueError`，文案与浮点路径 `not JSON compliant` 语义一致（AC-8）。

## 6. 快照

- baseline_snapshot = `35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（entry_count 62）
- review_snapshot   = `8486806b3c2380e2eb10178bb0f986831f645f5dc27efe213b844b456244fa03`（entry_count 62）

判定：review 通过（status=passed）。
