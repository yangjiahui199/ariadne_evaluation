完成。

本轮 implement（req-7 用户可见说明文档）已实现并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`（`{"conclusion": "succeeded"}`）。

摘要：

- **实际变更**：`CHANGES.txt` 顶部新增 `Version 4.1.2 (unreleased)` 条目，补充 `simplejson.dumps` Decimal serialization 的新行为/边界/兼容例子：
  - 有限 Decimal 精度无变化（仍 `str(d)`、保留尾零、不先转 float）；
  - 非有限 Decimal（NaN/sNaN/Infinity/-Infinity）遵循 `allow_nan`/`ignore_nan` 三种行为（默认 ValueError、`ignore_nan=True` 输出 `null` 覆盖 allow_nan、`allow_nan=True` 输出规范 token，sNaN/-NaN 归一化为 NaN），并覆盖嵌套值/键与双后端；
  - 6 项 doctest 兼容例子已对默认 C 路径验证通过（attempted=6, failed=0）。
  - `index.rst` / `encoder.py` 的 allow_nan/ignore_nan docstring 在此前轮次已补充，本轮核验与实现一致，未再改动运行时代码。

- **本地 review**：仅改说明文档，未改运行时代码、float 路径、依赖；文档与 `encoder.py`/`_speedups.c` 实际行为逐条一致。

- **UT**（命令/退出码已保存到 `implementations/logs/`）：
  - `python3 setup.py build_ext --inplace` → exit 0
  - `python3 -m unittest discover -s simplejson/tests` → C 路径 `Ran 225 tests, OK (skipped=30)`，exit 0
  - 纯 Python 路径（`_toggle_speedups(False)`）→ `Ran 225 tests, OK (skipped=41)`，exit 0
  - `python3 -m unittest simplejson.tests.test_float` → `Ran 6 tests, OK`，exit 0
  - 构建产物 `.so`/`build/`/`__pycache__` 已清理未提交。

- **快照**：`source_snapshot` 与 `test_snapshot` 未变，`review_snapshot` 随 CHANGES.txt 更新为 `9d61a52b…`（dev_sim snapshot 重算），全部记录进 `source.json`/`implementation.json`/`gate.json`/`changes.jsonl`，四项门禁 passed。