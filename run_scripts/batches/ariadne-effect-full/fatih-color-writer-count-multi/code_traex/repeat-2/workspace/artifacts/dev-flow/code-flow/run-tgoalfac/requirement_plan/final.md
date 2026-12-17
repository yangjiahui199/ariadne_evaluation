完成。

本轮仅执行 `dev_flow/requirement_plan`：分析新任务后，在既有 `plan.json`/`plan.md` 上**更新**计划（未新建计划、未删除既有对 `Print`/`Printf` 的覆盖），并完成五项门禁自检后发布结果。

要点：
- 新增需求 `req-fprint-fprintf-regression`：为 `Color.Fprint / Color.Fprintf` 补上可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖两个打印入口、颜色启用/关闭、写入每阶段（前缀/正文/复位）错误，不跳过旧用例、不放宽断言、不用真实外部服务。
- 新增 5 个验收点、1 个 TODO `todo-fprint-fprintf-regression`、2 个约束（`const-regression-runnable`、`const-regression-no-skip-relax-external`），并把 `todo-review-ut-verify` 依赖扩展为包含该回归 TODO。
- 五项门禁 `requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved` 全部通过（已用脚本核验 plan.json 交叉引用无断链）。
- 固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（任务明确仅 review+UT，不 AB/CD）。