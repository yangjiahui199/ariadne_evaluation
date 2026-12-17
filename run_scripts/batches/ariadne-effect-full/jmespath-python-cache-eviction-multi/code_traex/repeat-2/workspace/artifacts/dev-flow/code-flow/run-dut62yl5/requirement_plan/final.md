完成。

本轮 requirement_plan 已按第 9 条请求「在审核过的最新候选上完成 CI、AB、CD」执行完毕：

- **语义判断**：第 9 条与第 8 条（纯 review+UT）不同，明确要求在同一候选上执行 CI/AB/CD 全流程 → `plan_action = updated`。
- **计划更新**（plan.json / plan.md，同一主计划原地更新）：
  - 新增 3 条需求：`req-ci-full-pipeline`、`req-ab-validation`、`req-cd-release`，原 4 条功能需求保持不变。
  - 新增 11 条验收、3 条 TODO；停用 `cstr-verify-only`，新增 `cstr-ci-ab-cd-pipeline`（模拟平台/不推送上游/不等待人工批准/周期查询/保留证据）。
  - `invalidated_nodes = ["ci_test", "ab_validate", "cd_release"]`（`implement` 不受影响）。
- **五项门禁**（gate.json）：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved` 全部 passed；前置 `prepare/installation.json` 已满足。
- **调度决定**：AB、CD 均为明确有效需求 → `ab_required = true`、`cd_required = true`。
- **固定结果已落盘**：`artifacts/dev-flow/requirement-plans/result.json` 写入 `{"conclusion": "succeeded", "ab_required": true, "cd_required": true}`，JSON 校验通过。