完成

prepare 阶段执行完毕，四项门禁全部核验通过：

- **CLI**：`dev_sim` 0.2.9 可运行，`dev_sim snapshot . --project-root <root> --exclude . --json` 探测成功（`algorithm=sha256`、`entry_count=0`、有效 `snapshot_id`）。
- **Codex / Claude Code / TraeX skill**：三处均 `state=current`，`SKILL.md` 与 `references/snapshot.md` 均存在且可读，直接复用，无安装或覆盖。

已落盘产物：`installation.json`（`conclusion=succeeded`、`cli.snapshot_supported=true`、三处 skill `installed=true`）、`gate.json`、`cli-check.json`、`skill-check.json`、日志，并原子写入固定结果文件 `artifacts/dev-flow/prepare/result.json`：

```json
{"conclusion": "succeeded"}
```