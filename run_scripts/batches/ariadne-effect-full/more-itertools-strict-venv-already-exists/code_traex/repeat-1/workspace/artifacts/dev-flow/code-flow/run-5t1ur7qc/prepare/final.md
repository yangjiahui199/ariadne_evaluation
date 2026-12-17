完成。

prepare 阶段已核验并落盘成功：

- **CLI**：`dev_sim` 位于 `/usr/bin/dev_sim`，版本 `0.2.9`；实际执行 `dev_sim snapshot . --project-root <ROOT> --exclude . --json` 返回合法 `snapshot_id`、`algorithm=sha256`、`entry_count=0` → `snapshot_supported=true`。
- **Skill**：初始状态 `codex=current`、`claude-code=missing`、`traex=current`。仅对缺失的 claude-code 执行安装，安装后三项均为 `current`；codex、traex 复用未改写。
- **文件核验**：三处 `.codex/.claude/.trae/skills/dev-sim` 的 `SKILL.md` 与 `references/snapshot.md` 均存在且可读。

固定门禁文件已写入 `artifacts/dev-flow/prepare/result.json`：

```json
{"conclusion": "succeeded"}
```

业务产物也已落盘：`installation.json`、`gate.json`（四项 checks 全 `passed`）、`cli-check.json`、`skill-check.json`、`logs/prepare.log`。