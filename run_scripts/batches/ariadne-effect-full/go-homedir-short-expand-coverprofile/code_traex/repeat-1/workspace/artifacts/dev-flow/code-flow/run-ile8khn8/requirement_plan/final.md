完成。

`dev_flow/requirement_plan` 阶段已执行并核验通过：

- **前置核验**：prepare 安装成功（cli `snapshot_supported=true`，codex/claude-code/traex 三处 skill `installed=true`）。
- **需求分析**：确认 `homedir.Expand` 在 `homedir.go:29`（`path[0]`）与 `homedir.go:33`（`path[1]`）直接索引导致空串/单独 `~` 越界 panic；提取 8 项需求、9 项验收、6 项 TODO。
- **五项门禁**：`requirements_complete` / `acceptance_traceable` / `todos_traceable` / `dependencies_valid` / `policy_preserved` 全部 `passed`。
- **调度决定**：任务明确要求 AB 与 CD，故 `ab_required=true`、`cd_required=true`。
- **产物落盘**：`plan.json`（created）、`plan.md`、`input.json`、`source-files.json`、`gate.json`、`changes.jsonl`、`logs/analysis.log`。
- **固定门禁文件**已写入：

```json
{"conclusion": "succeeded", "ab_required": true, "cd_required": true}
```