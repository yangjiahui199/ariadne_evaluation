完成。

本阶段（dev_flow/implement）已完成并核验通过：

**实现变更**
- `simplejson/encoder.py` — `decimalstr` 改为 `is_nan()`→`'NaN'`（覆盖 sNaN/-sNaN）、`is_infinite()`→按符号 `'Infinity'`/`'-Infinity'`、否则 `str()`，并应用 `ignore_nan`→`null` / 默认 `ValueError` / `allow_nan`→规范 token。
- `simplejson/_speedups.c` — `encoder_encode_decimal` 改为 `is_nan()`/`is_infinite()` 判定，`JSON_ALLOW_NAN` 时输出 `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`（is_nan 统一 `JSON_NaN`），值/键分支均走该助手。
- `simplejson/tests/test_decimal.py` — 补充 sNaN/-sNaN 用例（值/嵌套），键用例覆盖可哈希的 NaN/±Infinity（sNaN 无法作 dict 键，已注释说明）。
- `index.rst` — 补充 sNaN 遵循 allow_nan/ignore_nan 且统一序列化为 `NaN`。

**验证（仅 review + UT）**
- `python3 setup.py build_ext --inplace` → 退出码 0
- `python3 -m unittest discover -s simplejson/tests` → 退出码 0，`Ran 226 tests ... OK (skipped=30)`
- 纯 Python 后端（`_toggle_speedups(False)`）下 test_decimal 12 用例 OK，双后端输出逐项一致
- review 快照 vs 基线仅 4 个预期文件变化，无新增/删除，未触碰保护路径

**产物**：`implementation.json`/`gate.json`/`source.json`/`changes.diff`/`changes.jsonl`/`logs` 均已更新，固定结果文件已写入 `{"conclusion": "succeeded"}`。构建目录与 .so 已清理，不提交。