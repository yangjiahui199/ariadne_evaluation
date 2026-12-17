完成。

prepare 阶段已核验通过并落盘：

- `dev_sim` CLI 可运行（`/usr/bin/dev_sim`，版本 0.2.9）
- snapshot 探测成功：`algorithm=sha256`、`snapshot_id=d49f5bb3...d2fabb`、`entry_count=0`
- Codex / Claude Code / TraeX 三处 dev-sim skill 均为 `current`，`SKILL.md` 与 `references/snapshot.md` 均已核验存在可读
- 业务产物（`installation.json`、`gate.json`、`cli-check.json`、`skill-check.json`、`logs/prepare.log`）已更新
- 固定门禁 `artifacts/dev-flow/prepare/result.json` 已原子写入 `{"conclusion": "succeeded"}`