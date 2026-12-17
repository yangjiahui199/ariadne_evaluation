# rule_review — 本地 review（TODO-3/REQ-8 用户可见说明，attempt 0004）

## 结论

通过。当前工作树相对基线（HEAD `eaca6cd5`）的实际变更仅涉及四个允许文件：

- `CHANGES.txt`（新增 Unreleased 条目，用户可见说明）
- `simplejson/encoder.py`（Decimal 相关分支 + 编码参数文档串）
- `simplejson/_speedups.c`（仅 Decimal 相关分支）
- `simplejson/tests/test_decimal.py`（回归用例）

无依赖改动、无 C 编码器禁用、无浮点路径改动；`build/` 与 `.so` 被 `.gitignore` 覆盖，不提交。

## 变更文件核验

`git diff --name-only`（tracked，未提交）：

```
CHANGES.txt
simplejson/_speedups.c
simplejson/encoder.py
simplejson/tests/test_decimal.py
```

`git diff` 的 sha256 与 `artifacts/dev-flow/implementations/changes.diff` 完全一致（`3420d0788001987a3877718bd86f393ce58d08dd9782be6a240af2dc450f3da5`）。

review manifest 相对 baseline（`35dcd71e…`）仅 4 个文件内容变化（CHANGES.txt、_speedups.c、encoder.py、test_decimal.py），其余文件 sha256 均与基线一致。

## 逐文件 review

### CHANGES.txt（本轮新增，用户可见说明）

- 在 `Version 4.1.1` 之前新增 `Unreleased` 条目，说明 `use_decimal` Decimal serialization 对非有限 Decimal（NaN/sNaN/±Infinity）应用与 float 相同的 `allow_nan`/`ignore_nan` 策略，两个编码后端一致；`allow_nan=False`（默认）拒绝、`ignore_nan=True` 输出 `null`（覆盖 allow_nan）、`allow_nan=True` 输出规范 token（sNaN 归一 NaN）；有限 Decimal 不变（保留 `str()` 完整精度与既有尾零，如 `1.50`/`0.00`，不先转 float）。
- 内容与纯 Python（`decimalstr`）与 C（`encoder_encode_decimal`）两后端实现一致（见下）。
- 仅说明性变更，未新增功能、未改依赖、未触及 C 编码器开关。

### simplejson/encoder.py（文档串 + 功能代码）

本轮（REQ-8）文档串变化：

- `allow_nan` 说明（约 183–185 行）：补充“非有限 Decimal 在 `use_decimal` 为真时遵循同一策略，见 use_decimal”。
- `use_decimal` 说明（约 215–227 行）：补充有限 Decimal 保留 `str()` 精度与尾零、不先转 float；非有限 Decimal 三策略（allow_nan=False 抛 ValueError / ignore_nan=True 输出 null 且覆盖 allow_nan / allow_nan=True 输出 NaN/Infinity/-Infinity，sNaN 归一 NaN）。
- `ignore_nan` 说明（约 258–260 行）：补充非有限 Decimal 遵循同一策略、亦输出 null。

功能代码（前序轮次，已核验）：

- 新增 `decimalstr` 闭包（约 390–409 行）：`is_finite()` → `str(o)`；`is_nan()`（含 sNaN）→ `'NaN'`；`is_infinite() and is_signed()` → `'-Infinity'`；否则 `'Infinity'`；随后 `ignore_nan` 优先 → `'null'`，`not allow_nan` → `ValueError`。
- `_make_iterencode` 增 `_decimalstr` 形参，`iterencode` 传入 `decimalstr`；4 处 Decimal 分支由 `str(...)` 改为 `_decimalstr(...)`。
- `floatstr` 与 `isinstance(value, float)` 分支未改动（浮点路径无漂移）。
- `c_make_encoder is not None` 分支保留，未禁用 C 编码器、未强制回退。

### simplejson/_speedups.c（前序轮次，未变）

- 新增 `encoder_encode_decimal`（约 2835–2900 行）：`is_finite()` 真 → `PyObject_Str`；`!allow_or_ignore_nan` → `ValueError`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`；否则 `is_nan()`（sNaN 亦命中）→ `JSON_NaN`，`is_infinite()` 后 `is_signed()` 分流 `JSON_NegInfinity`/`JSON_Infinity`。
- `encoder_stringify_key` 与 `encoder_listencode_obj` 的 Decimal 分支由 `PyObject_Str` 改为 `encoder_encode_decimal`。
- `encoder_encode_float` 及浮点相关代码未动；未禁用 C 编码器（`make_encoder` 仍为导出 C `Encoder`，wiring 校验通过）。

### simplejson/tests/test_decimal.py（前序轮次，未变）

- `NUMS` 增加 `"1.50"`、`"0.00"`；新增 7 个回归用例（nonfinite deny/ignore/allow/nested/key + trailing_zeros + float_no_drift）。
- 覆盖非有限 Decimal 三策略（标量/嵌套值/字典键）、有限精度与尾零（含 `Decimal('0.00')` 与多位有效数字，不先转 float）、普通 float 无漂移对照；无跳过旧用例、无放松既有断言、无真实外部服务。

## 规则约束核验

| 约束 | 结果 |
| --- | --- |
| 仅允许文件（encoder.py / _speedups.c Decimal 分支 / test_decimal.py / CHANGES.txt 及编码参数文档串） | 通过（diff 仅 4 文件） |
| 不改依赖、不禁用 C 编码器 | 通过（pyproject.toml/setup.py 未变；wiring `c_make_encoder is make_encoder` 成立，`c_make_encoder is None` 为 False） |
| build/ 与 .so 不提交 | 通过（gitignored） |
| 有限 Decimal 精度/尾零与普通 float 无漂移 | 通过（`str(o)`/`PyObject_Str`，float 路径未动） |
| 有限 Decimal 不先转 float | 通过（无 `float()`/`double` 中间转换） |
| 用户可见说明只更新说明、不新增功能，且与两后端一致 | 通过（CHANGES.txt 与 encoder.py 文档串为纯说明；内容与 `decimalstr`/`encoder_encode_decimal` 一致） |
| 回归可由 unittest discover 发现并运行 | 通过（UT 阶段实测 227 tests OK skipped=30，test_decimal 13 用例无 skip） |

## 快照

- source_snapshot: `324c759e0703e0ab71297e2387599bdb922b26d25c00a858db2b5f182878ec5c`
- test_snapshot: `c88d4c7402c131f951b5abb448becae8b40746ee188a944c508adb42d90b0d87`
- review_snapshot: `7d3fd217a7cdd21e09010134193f22cc54e0a2790ca07129b722bdd4ee11ef3a`
- baseline_snapshot（review）: `35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`

相对前次 CI（attempts/0003）刷新说明：本轮仅新增 `CHANGES.txt` 条目并补充 `encoder.py` 的 allow_nan/ignore_nan/use_decimal 文档串（REQ-8 用户可见说明）；`_speedups.c` 与 `test_decimal.py` 未变。
