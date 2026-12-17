完成

prepare 阶段已重新核验并落盘：
- `dev_sim` 0.2.9 可运行，snapshot 探测通过（`algorithm=sha256`、`entry_count=0`、有效 `snapshot_id`）。
- 三个 agent skill（codex / claude-code / traex）均为 `current`，`SKILL.md` 与 `references/snapshot.md` 存在且可读，无需重写。
- 已更新 `gate.json`、`cli-check.json`、`skill-check.json` 及日志，并写入固定结果文件 `artifacts/dev-flow/prepare/result.json`：`{"conclusion": "succeeded"}`。