完成。

本阶段 `requirement_plan` 已执行并核验通过，固定结果已落盘：

- `artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

本次为对既有计划的修改（plan_action=updated）：新增文档需求 `req-fprint-fprintf-doc`（在 `color.go` 公开 GoDoc 或 `README.md` 补充 `Fprint/Fprintf` 的新行为、边界与兼容例子——带颜色实际字节数、局部写失败与不再写后续片段的契约），并配套 4 个验收点、`todo-fprint-fprintf-doc`（document）、约束 `const-doc-only`，细化 `const-scope` 允许 `color.go` 公开 GoDoc 注释，扩展 `todo-review-ut-verify` 依赖。五项门禁全部 passed；`invalidated_nodes=["implement", "ci_test"]`。AB/CD 按任务明确要求均为 `false`（仅 review + UT）。