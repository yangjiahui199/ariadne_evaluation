# rule_review 本地 review 结论（attempt 0004）

结论：**通过**。当前候选的实际变更严格限定在允许范围内，无依赖/配置改动，无越界文件新增/删除，C 编码器未禁用。

重验原因：attempt 0003 之后 `simplejson/tests/test_decimal.py` 增补了 `TestDecimalBackends.test_python_and_c_backends`（单次 `unittest discover` 内切换 `_toggle_speedups(False)`/`(True)` 覆盖纯 Python 与 C 两种后端）并补全有限精度/尾零断言（`Decimal('0.00')`、多位有效数字、嵌套/键位置），review 范围内容变化，按当前状态重验（REQ-10/REQ-11、AC-14/AC-15）。

## 1. 范围与文件清单

- `git diff --name-only HEAD` 仅含 3 个文件，全部位于允许范围（`encoder.py`/`_speedups.c` 仅 Decimal 分支为前序已完成实现，`test_decimal.py` 为本轮回归测试）：
  - `simplejson/encoder.py`
  - `simplejson/_speedups.c`
  - `simplejson/tests/test_decimal.py`
- review scope 用 `dev_sim snapshot --manifest` 计算，entry_count 62 = 基线 62，无文件新增/删除；仅上述 3 个文件内容与 HEAD 不同（逐文件 sha256 比对确认）。
- 依赖/配置文件（`pyproject.toml`、`setup.py`、`MANIFEST.in` 等）零改动（CON-2 满足）。
- 构建目录 `build/` 与 `.so` 均 gitignored 且当前不存在；未提交任何构建产物（CON-4 满足）。
- `git status --porcelain` 除上述 3 个修改文件外，仅 `.ariadne/`、`.codex/`、`.trae/`、`artifacts/` 四个运行器目录（review scope 已排除），无其它新增项。

## 2. encoder.py（纯 Python 后端，前序已完成实现）

- 新增 `decimalstr(o, allow_nan, ignore_nan)`：`is_nan()`→`'NaN'`（sNaN 归入 NaN）；`is_infinite()`→按 `is_signed()` 输出 `'-Infinity'`/`'Infinity'`；**其余返回 `str(o)`（有限 Decimal 保留完整精度与已有尾零，未经 `float()`）**；随后 `ignore_nan`→`'null'`，`not allow_nan`→`ValueError`。
- 接入 4 个 Decimal 分支（`_iterencode_list` 值、`_iterencode_dict` 值、`_iterencode` 值、`_stringify_key` 键），有限值路径仍 `str(...)`。
- `_make_iterencode` 签名与两处调用同步；`floatstr` 浮点路径未改动（REQ-9/AC-13）。

## 3. _speedups.c（C 后端，前序已完成实现，仅 Decimal 分支）

- 新增 `encoder_encode_decimal`，复用 `allow_or_ignore_nan` 与 `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`/`_encoded_const(Py_None)`；非有限按 deny/ignore/allow 处理，**有限值 `PyObject_Str(obj)`（未经 `float()`）**。
- 接入 `encoder_listencode_obj`（值）与 `encoder_stringify_key`（键）两处；顶部前置声明；引用计数与 `encoder_encode_float` 同构；浮点路径 `encoder_encode_float` 未改动。

## 4. test_decimal.py（本轮回归测试）

- `TestDecimal` 类：非有限 Decimal 值/键/嵌套位置 × 三种策略（`allow_nan=False` 拒绝抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出 `NaN`/`Infinity`/`-Infinity`，sNaN 归入 `NaN`）；有限精度/尾零（`0.00`、`1.50`、`10.00`、`100.500`、`1234567890.1234567890` 等输出等于 `str(d)`，覆盖 list/dict 值位置与 dict 键位置）；`test_float_no_drift` 验证普通 float 无漂移。
- `TestDecimalBackends` 类新增 `test_python_and_c_backends`（`@skip_if_speedups_missing`）：先断言 C 扩展接线（`encoder.c_make_encoder is make_encoder`、`scanner.c_make_scanner is make_scanner` 且非 None），默认 C 后端跑 `_assert_battery`，再 `json._toggle_speedups(False)` 切纯 Python 后端跑同一 battery（并断言 `c_make_encoder is None`），`finally` 中 `_toggle_speedups(True)` 恢复并复验接线。单次 `python3 -m unittest discover -s simplejson/tests` 即覆盖两种后端（REQ-11/AC-15），未跳过现有用例、未放宽断言、未使用真实外部服务（CON-8/AC-14）。
- 未以禁用 C 编码器或强制回退纯 Python 作为手段（`_toggle_speedups` 仅用例内临时切换且 `finally` 恢复，CON-3 满足）。

## 5. 一致性与无回归

- 两后端行为一致；有限 Decimal 精度/尾零保留；`use_decimal=False` 时非有限 Decimal 仍走 default()/TypeError（AC-7）。
- 错误类型为 `ValueError`，文案与浮点路径 `not JSON compliant` 语义一致（AC-8）。
- 浮点路径（`floatstr`/`encoder_encode_float`）未改动（REQ-9/AC-13）。

## 6. 快照

- baseline_snapshot = `35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（entry_count 62）
- review_snapshot   = `ec8cbf52c12cfc9b5f809806278eedb356d10b4eb677d15f8af8ebd171f5636a`（entry_count 62）
- source_snapshot   = `e2d5038060d527cc3eaf74f633b16558f2c3ca033037849719e69d1e3f823256`（entry_count 5）
- test_snapshot     = `138b7d4beb5b06a7526119e13c223f7483616d880e0041f088ca0cbce6ea6cc6`（entry_count 35）

判定：review 通过（status=passed）。
