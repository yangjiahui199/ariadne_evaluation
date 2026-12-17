完成

prepare 阶段已核验通过并落盘：
- `dev_sim` CLI 0.2.9 可运行，snapshot 探测返回 `snapshot_id`（sha256）、`entry_count=0`，`snapshot_supported=true`
- 三处 dev-sim skill（`.codex` / `.claude` / `.trae`）状态均为 `current`，`SKILL.md` 与 `references/snapshot.md` 均可读，无需安装/更新
- 已刷新 `cli-check.json`、`skill-check.json`、`gate.json`，并追加日志
- 固定结果已写入 `artifacts/dev-flow/prepare/result.json`：`{"conclusion": "succeeded"}`