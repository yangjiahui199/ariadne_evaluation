完成。

本轮已按要求执行 dev_flow/requirement_plan 阶段，完成需求分析与计划更新，并发布固定门禁结果。

**执行内容**
- 识别本轮为「修改（updated）」：在原主计划 `plan.json` 上追加 turn 6 的 `--jsonl` 表达式入口需求，不另起计划。
- 新增需求 R-031..R-039：位置表达式与 `-e/--expr-file` 分别可用、两者同时提供报用法错误退出 1、表达式语法错误退出 1、`--ast` 与 `--jsonl` 组合报用法错误、实际开启的 `--unquoted` 与 `--jsonl` 组合报用法错误、`--unquoted=false` 不算开启且旧 CLI 行为不变、更新 README、补充测试。
- 扩展 R-011/R-012/R-013/R-018（旧模式不变、回归测试范围、退出码矩阵 0/1/2/3）。
- 新增 TODO T-025..T-029；对账 turn 5 完成记录，T-021..T-024 置为 implemented，T-010 复验并更新依赖。
- 约束调整：README.md 因本轮明确要求更新而从 `protected_paths` 移出，纳入可修改范围；`invalidated_nodes=["implement","ci_test"]`。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过，写入 `gate.json`；分析记录写入 `logs/0006-analysis.md`，变更追加 `changes.jsonl`。

**调度决定**
- `ab_required=false`、`cd_required=false`（本轮明确不需要 AB、CD）。

**固定门禁结果**（已落盘并通过 schema 校验）：
`artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

说明：本轮仅执行 requirement_plan 规划阶段；`jp.go`/README 修改、测试补充以及 `go test ./...` 与覆盖率运行属于下游 implement/ci_test 阶段，已按计划作为 T-025..T-029、T-010 安排，不在本阶段执行。