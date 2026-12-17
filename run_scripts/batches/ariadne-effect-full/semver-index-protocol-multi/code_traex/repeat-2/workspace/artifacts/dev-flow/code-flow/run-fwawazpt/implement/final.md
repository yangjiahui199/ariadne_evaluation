已完成 implement 阶段。

**实现内容**
- `src/semver/version.py`：`__getitem__` 对非 slice 索引改用 `operator.index()` 取得等效 int 后再构造 slice，保持负索引 `IndexError` 限制，未引入第三方依赖。
- `tests/test_index.py`：新增 `_Index`（实现 `__index__`）类、`test_version_info_should_accept_index_protocol`（8 个正索引参数化）与 `test_version_info_should_reject_negative_index_protocol`。

**本地 review 与 UT**
- review manifest 相对基线仅 `src/semver/version.py`、`tests/test_index.py` 两文件变化，无新增/删除文件，范围合规。
- 隔离 pytest（`test_deps` 安装 `pytest>=8,<10`）执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`：退出码 0，`139 passed`。

**落盘**
- 固定结果文件 `artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。
- 业务产物（`source.json`、`implementation.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`logs/ut.log`、`logs/implement.log`）与 `worktree/scope.json`、`worktree/baseline.json` 均已更新，`invalidated_nodes=["ci_test"]`。