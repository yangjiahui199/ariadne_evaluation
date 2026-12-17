完成。

本轮实现（dev_flow/implement）已核验通过并发布固定结果：

- **result.json**：`{"conclusion": "succeeded"}`
- 代码逻辑无需改动（`__getitem__` 已用 `operator.index()` 归一化，对仅有 `__int__` 的对象及 str/float/None 等非索引类型天然抛 TypeError，负索引与缺失部分仍抛 IndexError）。
- 实际变更：
  - `tests/test_index.py`：新增 `IntOnly` 类型及 TypeError 边界测试（单元素 + slice 起点/终点）。
  - `src/semver/version.py`：docstring 补充 `:raises TypeError:` 说明。
  - `changelog.d/511.feature.rst`、`docs/usage/access-parts-through-index.rst`：补充非索引类型仍抛 TypeError 的说明。
- 本地 review 与快照（source/test/review 三组）已按共享口径重算并落盘，改动范围仅限允许文件，`tests/test_compare.py`、`pyproject.toml`、`uv.lock` 等未改动。
- 隔离 pytest（`pytest 9.2.0`）执行命令 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0，结果 **169 passed**。未执行模拟编译/部署/功能测试/AB/CD。