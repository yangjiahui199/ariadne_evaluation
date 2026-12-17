完成。

implement 阶段已按契约执行并发布通过结果。摘要：

- **前置核验**：`prepare` 与 `requirement-plans` 的 `result.json` 均为 `succeeded`，计划含 REQ-1..6 与 TODO-1..4。
- **实现（TODO-1）**：`src/semver/version.py` 引入 `operator`，`__getitem__` 用 `operator.index()` 归一化单元素索引，保留负索引 `IndexError("Version index cannot be negative")` 与 slice 行为，并更新 docstring。
- **测试（TODO-2）**：`tests/test_index.py` 新增 `IndexType`（`__index__` 协议）及正位置、等价 int、负位置、越界用例。
- **文档（TODO-3）**：新增 `changelog.d/511.feature.rst`，更新 `docs/usage/access-parts-through-index.rst`。
- **验证（TODO-4）**：本地 review + 隔离 pytest（`test_deps=$(mktemp -d); pip install --target "$test_deps" "pytest>=8,<10"`，实际 `/tmp/tmp.0OcT5zlfzM`，pytest 9.2.0），执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` → 退出码 0，`143 passed in 0.26s`。
- **范围核验**：review 快照对比基线仅 4 个文件变化（新增 changelog、修改 version.py/test_index.py/索引文档），未触碰 `tests/test_compare.py`、依赖等受保护路径。

产物已落盘：`implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json`、`logs/`，四项实现门禁全部 `passed`。

固定结果文件已原子写入：
`artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`