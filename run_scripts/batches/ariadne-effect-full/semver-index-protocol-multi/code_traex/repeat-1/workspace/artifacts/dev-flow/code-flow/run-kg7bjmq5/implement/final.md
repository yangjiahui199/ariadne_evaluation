完成。

本阶段（dev_flow/implement）已核验并发布结果：

- **前置**：prepare `succeeded`（dev_sim 0.2.9，`snapshot_supported=true`）、requirement-plans `succeeded`，均已满足。
- **实现核验**：`Version.__getitem__` 已用 `operator.index()` 归一化单元素索引与 slice 起点/终点（`src/semver/version.py`）；回归已落在 `tests/test_index.py`，覆盖自定义索引（`IndexType`）、切片（`IndexType` 起点/终点）以及仅实现 `__int__` 的错误输入（`IntOnly`），无 `skip/xfail`、未放松断言、未使用真实外部服务。
- **review**：review 快照 vs 基线仅 `changelog.d/511.feature.rst` 新增 + `src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst` 修改，均在允许范围内；`tests/test_compare.py`、依赖文件未改动。
- **UT**：隔离 pytest 命令 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` → 退出码 0，`169 passed in 0.20s`。
- **快照**：source/test/review 与既有核验记录一致（无代码变更，本轮 `reused`）。
- **固定结果**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。