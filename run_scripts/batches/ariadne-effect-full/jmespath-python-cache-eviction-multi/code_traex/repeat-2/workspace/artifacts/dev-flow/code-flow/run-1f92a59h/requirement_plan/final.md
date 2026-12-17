完成。

本轮 requirement_plan 阶段已执行完毕并核验通过：

- **判定**：第 6 条为「新增本需求的自动化回归」，属修改（updated），在既有主计划上追加，未另建 plan。
- **plan.json/plan.md**：细化 `req-cache-eviction-race`（显式模拟 KeyError/RuntimeError 两种异常）与 `req-cache-fifo-eviction`（缓存顺序回归）；新增验收 `acc-keyerror-runtimeerror-simulated`、`acc-cache-order-regression`、`acc-regression-no-global-state-rewrite`；新增约束 `cstr-no-global-state-rewrite`、`cstr-no-skip-no-relax-no-external`；更新相关 TODO 与 `invalidated_nodes=["implement","ci_test"]`。
- **门禁**：五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
- **调度决定**：任务明确不执行 AB/CD，故 `ab_required=false`、`cd_required=false`。
- **固定结果**：`artifacts/dev-flow/requirement-plans/result.json` 已写入 `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`，JSON 已校验、字段类型为布尔。