完成。

implement 阶段已执行完毕并核验通过，固定结果文件已写入：

`artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`

**实现内容**

- `more_itertools/more.py`：`numeric_range.__eq__` 将 `len(self)/len(other)` 改为 `self._len/other._len`，`__hash__` 将 `len(self)` 改为 `self._len`，其余算法不变。超大区间（逻辑长度超过 `sys.maxsize`）的比较与哈希不再触发 `OverflowError`，且 `__len__` 仍按协议保留（`len()` 对超大区间继续抛 `OverflowError`）。
- `tests/test_more.py`：新增 4 个回归测试（超大区间 `==`/`!=` 与内置 `range` 对齐、正反向不同止点但序列相同、哈希与内置 `range` 一致、可作字典键、`len()` 抛 `OverflowError`）。
- `docs/versions.rst`：Unreleased 段补充变更说明。

**本地验证结果（全部通过）**

- `python3 -m compileall -q more_itertools` → exit 0
- `python3 -m unittest tests.test_more.NumericRangeTests` → OK（27 项）
- `python3 -m unittest discover -s tests` → OK（937 项）

**门禁与快照**

- review 范围 manifest 比对确认仅 3 个允许文件变化（`more_itertools/more.py`、`tests/test_more.py`、`docs/versions.rst`），无新增/删除/受保护路径改动。
- `source_snapshot=4a34ad3f…`、`test_snapshot=c2e02a52…`、`review_snapshot=1ebbc7f9…`、基线 `14987cd4…` 已落盘到 `source.json`/`implementation.json`/`worktree/baseline.json`。
- 四项实现门禁（`todos_implemented`、`diff_valid`、`scope_valid`、`snapshot_recorded`）均 passed。

实现进度记为“已实现，待 CI 验证”，并已使 `ci_test`、`ab_validate`、`cd_release` 旧证据失效。