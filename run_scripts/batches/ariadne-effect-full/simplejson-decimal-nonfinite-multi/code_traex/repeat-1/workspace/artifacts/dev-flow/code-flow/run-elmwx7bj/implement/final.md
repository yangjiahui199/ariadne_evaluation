完成。

implement 阶段已完成并通过四项门禁，固定结果文件已写入 `{"conclusion": "succeeded"}`。

实现摘要（对应 plan.json 的 R1/R2/R3 与 T1–T4）：

- **`simplejson/encoder.py`**（纯 Python 后端）：新增 `decimalstr` 助手，用 `is_finite()` 判定非有限 Decimal，`ignore_nan`→`null`、默认→`ValueError`、`allow_nan`→`str()`（NaN/Infinity/-Infinity），有限值仍 `str()` 保留精度；三处值分支与 `_stringify_key` 键分支统一改走 `_decimalstr`。
- **`simplejson/_speedups.c`**（C 后端）：新增 `encoder_encode_decimal`，复用 `s->allow_or_ignore_nan`（`JSON_IGNORE_NAN`→null、未设→ValueError、`JSON_ALLOW_NAN`→`PyObject_Str`），有限值走 `PyObject_Str`；`encoder_stringify_key` 与 `encoder_listencode_obj` 的 Decimal 分支接入。
- **`simplejson/tests/test_decimal.py`**：新增非有限值/键用例（AC1–AC6）与有限精度用例。
- **`index.rst`**：`use_decimal` 说明补充非有限 Decimal 遵循 allow_nan/ignore_nan。

核验证据：

- 全量 `_cibw_runner`：`Ran 458 tests ... OK (skipped=71)`（C 路径 + 纯 Python 路径双跑）。
- `test_decimal` 两后端各 12 用例通过；C 扩展 wiring check 通过。
- 严格 CFLAGS（含 `-Wdeclaration-after-statement -Werror`）重建无告警。
- review 快照 vs 基线：仅 4 个预期文件变化，无新增/删除；未触碰保护路径与依赖。

产物已落盘至 `artifacts/dev-flow/implementations/`（implementation.json、gate.json、source.json、changes.diff、changes.jsonl、input.json、logs/）及 `artifacts/dev-flow/worktree/`（scope.json、baseline.json）。