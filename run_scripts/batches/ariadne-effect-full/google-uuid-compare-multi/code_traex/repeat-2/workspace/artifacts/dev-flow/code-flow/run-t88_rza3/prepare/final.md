完成

prepare 阶段已核验通过并落盘固定结果：

- **CLI**：`dev_sim` 0.2.9（`/usr/bin/dev_sim`），snapshot 探测成功（`algorithm=sha256`、有效 `snapshot_id`、`entry_count=0`）。
- **skills**：codex 与 traex 原为 `current`（复用未重装），claude-code 原为 `missing`，已通过 `dev_sim skill install --agent claude-code` 安装；三项现均为 `current`，且 `SKILL.md`、`references/snapshot.md` 均可读。
- **门禁四项**：`passed`。

业务产物已写入 `artifacts/dev-flow/prepare/`（`installation.json`、`gate.json`、`cli-check.json`、`skill-check.json`、`logs/install.log`），固定最小结果 `result.json` 已原子写入 `{"conclusion": "succeeded"}`。