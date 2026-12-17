完成

prepare 阶段已核验通过并落盘：

- dev_sim CLI 0.2.9 可运行（`/usr/bin/dev_sim`）
- snapshot 探测成功：`algorithm=sha256`、`entry_count=0`、有效 `snapshot_id`
- Codex / Claude Code / TraeX 三处 skill 状态均为 `current`，`SKILL.md` 与 `references/snapshot.md` 均存在可读
- `gate.json` 四项全 `passed`，`installation.json` 成功入口已更新
- 固定结果 `artifacts/dev-flow/prepare/result.json` 已写入 `{"conclusion": "succeeded"}`