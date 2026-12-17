完成。

本阶段（dev_flow/implement）已执行完毕并核验通过：

- **实现**：`src/semver/version.py` 的 `Version.__getitem__` 现对 slice 的 `start`/`stop`（非 `None`）用 `operator.index()` 归一化，重建 `slice(start, stop, step)` 以保留原步长与 `None` 缺省起止，并维持负索引限制与单元素返回规则；单元素 `__index__` 归一化保留。
- **测试**：`tests/test_index.py` 新增 slice 起点/终点为 `IndexType`（`__index__`）的用例，覆盖两侧/单侧混合/缺省起止/步长/负步长/单元素规则/负起点终点。
- **文档**：更新 `changelog.d/511.feature.rst` 与 `docs/usage/access-parts-through-index.rst`。
- **本地 review**：改动仅限允许范围（version.py、test_index.py、changelog.d、索引文档），`tests/test_compare.py`、依赖文件等未改动。
- **隔离 UT**：`PYTHONPATH="src:/tmp/tmp.3agMEqGuQm" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` → 退出码 0，`157 passed`。

固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。