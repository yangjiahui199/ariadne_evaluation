完成。

implement 阶段已核验通过并发布最小结果到 `artifacts/dev-flow/implementations/result.json`：

```json
{"conclusion": "succeeded"}
```

本次实现内容：

- **根因**：`boltons/fileutils.py` 的 `rotate_file` 在逆序顺延后额外执行 `os.remove(kept_names[-1])`，误删了刚顺延进窗口的最老一代。
- **修复**：删除该额外 `os.remove`，使 `keep=N` 保留 N 代、`keep=1` 始终留下最新备份（`boltons/fileutils.py:727` 起仅保留 `return`）。
- **测试**：修正两个原本断言错误行为的既有用例，并新增 keep=5 满代、keep=1 多次轮转、稀疏备份、keep=0 报错不改文件的回归测试。
- **CHANGELOG**：新增一条 `rotate_file` 修复记录。

本地验证全部通过：`compileall` OK，`pytest tests/test_fileutils.py` 16 passed，`pytest tests/test_fileutils.py tests/test_pathutils.py` 21 passed。

已落盘业务产物：`source.json`（源码/测试/评审三组快照）、`implementation.json`（TODO→文件映射与进度 `implemented_pending_ci`）、`gate.json`（四项门禁全 passed）、`changes.diff`、`changes.jsonl`、`input.json`、`logs/`，以及 `worktree/scope.json`、`worktree/baseline.json`。变更仅涉及允许的三个文件，`invalidated_nodes` 标记为 `ci_test`、`ab_validate`、`cd_release`，交由后续阶段验证。