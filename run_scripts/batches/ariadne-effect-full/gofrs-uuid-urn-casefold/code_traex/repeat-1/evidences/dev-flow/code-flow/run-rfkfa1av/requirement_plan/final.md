完成

requirement_plan 阶段已执行完毕并落盘成功：

- **固定结果** `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion":"succeeded","ab_required":true,"cd_required":true}` —— AB/CD 均为任务明确要求，故写 `true`。
- **业务产物**：`input.json`（本次 task）、`plan.json`（主计划，9 项需求 / 9 条验收 / 6 项 TODO 及依赖与约束）、`plan.md`、`source-files.json`、`gate.json`（五项门禁全 passed）、`changes.jsonl`、`logs/analysis.log`。
- **前置核验**：`prepare/installation.json` 已 succeeded，CLI 与三处 skill installed=true、`cli.snapshot_supported=true`，无需 prepare_required。
- **计划要点**：仅修改 `codec.go` 的 URN 前缀比较为 ASCII 大小写不敏感（如 `strings.EqualFold`），新增 `_test.go` 覆盖混合大小写前缀与边界；CI/AB/CD 参数按任务原样记录，依赖顺序为 CI → AB → CD（CD 依赖 CI 与 AB）。