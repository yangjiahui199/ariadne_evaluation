完成。

本轮 implement（R7：更新用户可见说明）已按 plan.json 落实并核验通过：

**文档变更（仅说明，无代码/测试变更）**
- `index.rst`：`dumps()` 的 `use_decimal` 段落展开，写清有限 Decimal 精度与尾零格式无变化（`Decimal('0.00')`→`0.00`、`Decimal('1.10')`→`1.10`，不先转 float），以及非有限值（NaN/sNaN/Infinity/-Infinity）在 `allow_nan`/`ignore_nan` 下的行为（默认 `allow_nan=False` 抛 ValueError；`allow_nan=True` 输出规范 token，所有 NaN 变体含 sNaN 统一为 `NaN`、±Infinity 按符号输出；`ignore_nan=True`→`null` 且覆盖 `allow_nan`），并附 4 个 doctest 兼容示例。
- `CHANGES.txt`：顶部新增 `Unreleased` 条目记录同一行为、边界与兼容例子。

**本地 review 与 UT**
- review 快照 vs baseline：`added=[]`、`removed=[]`，changed 仅 5 个预期文件，无受保护路径变化。
- `python3 setup.py build_ext --inplace` → exit 0。
- `python3 -m unittest discover -s simplejson/tests` → exit 0，`Ran 226 tests ... OK (skipped=30)`。
- 纯 Python 后端（`_toggle_speedups(False)`）test_decimal+test_float → 18 用例 OK。
- `index.rst` doctest → OK（新增示例通过）。
- wiring 检查通过（默认 C 加速路径保留）。

**产物**
- `artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`（唯一门禁）。
- 同步更新 `implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json` 与执行日志；source/test 快照未变，review 快照更新为 `2cb0b7e8…`（构建产物 `.so`/`build/` 已清理）。