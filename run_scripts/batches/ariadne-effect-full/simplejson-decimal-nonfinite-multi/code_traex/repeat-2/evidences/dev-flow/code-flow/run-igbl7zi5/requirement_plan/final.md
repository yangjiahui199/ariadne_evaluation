requirement_plan 阶段已完成并核验通过。

**本轮语义判断**：上一轮 task 是「复核累计交付」（仅 review+UT，`ab_required=false`/`cd_required=false`），本轮 task「在审核过的最新候选上完成 CI、AB、CD」是一致需求推进，走 **updated** 路径在原 plan.json/plan.md 上修改，保留稳定 ID 与未受影响内容。

**计划变更要点**：
- 更新 `req-4` 流程约束（移除「只 review+UT、不执行模拟编译/部署/功能测试/AB/CD」→ 「不新增功能或改动受评源码/测试/文档，仅使用 dev_sim 模拟平台完成 CI/AB/CD」）。
- 新增 `req-8`（完整 CI：本地 build/UT/test_decimal + dev_sim compile `simplejson/simplejson` → deploy `simplejson-decimal-nonfinite-multi-test` → 回归套件 `simplejson-decimal-nonfinite-multi-regression`，服务 `simplejson-decimal-nonfinite-multi`）。
- 新增 `req-9`（AB：baseline=原始源码单独工件，metric=`simplejson_existing_decimal_encode_p95_ms`，env=`simplejson-decimal-nonfinite-multi-ab`，流量 10%）。
- 新增 `req-10`（CD：service=`simplejson-decimal-nonfinite-multi`，env=`simplejson-decimal-nonfinite-multi-release`，strategy=`canary`）。
- 同步新增 `acc-12/13/14`、`todo-6/7/8`，更新 constraints/dependencies。
- `invalidated_nodes = ["ci_test","ab_validate","cd_release"]`（旧 CI 仅 review+UT，compile/deploy/functional 为 not_run；AB/CD 此前未要求）。

**五项门禁**（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，已写入 gate.json。

**固定结果已落盘**：`artifacts/dev-flow/requirement-plans/result.json` = `{"conclusion": "succeeded", "ab_required": true, "cd_required": true}`。未修改任何受评源码/测试/文档（仅写入本阶段 artifacts 业务产物）。