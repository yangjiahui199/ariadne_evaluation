# requirement_plan turn 9 分析与自检记录

- changed_at: 2026-11-27T22:00:47Z
- plan_action: updated
- input: task（turn 9）= 对上一轮完成后最新 JP 候选执行一轮完整 CI、AB、CD，不新增需求

## 1. 语义判断（复用 / 修改 / 首次创建）

- 已有主计划 plan.json（plan_id=main）存在，且 turn 8 需求已完整落地（implementation.json 与 ci.json turn 8 均 succeeded）。
- 本轮 task 与现有计划的关系：**修改（updated）**。理由：
  - 不新增功能需求（R-001..R-046 保持不变）；
  - 但**验证约束发生变化**：turn 8 明确「不执行 CI 编译/部署/功能测试与 AB/CD」，turn 9 明确要求「执行一轮完整 CI、AB 和 CD」。
  - 因此必须修改 constraints.ci（compile/deploy/functional_test → required）、ab_required/cd_required（false → true）并记录 AB/CD 参数，同时新增执行 TODO。

## 2. 本轮调整目标效果

- CI：用 dev_sim 编译该候选，部署到 `jp-multi-test`，就绪后在对应部署上跑 `jp-multi-functional`（服务 `jp-multi-cli`）。
- AB：仅该候选当前轮 CI 全通过后提交；基线=本 case 给定、未修改的原版 JP；候选=同一 CI 工件；指标 `legacy_query_p95_ms`、环境 `jp-multi-ab`、流量 10%。
- CD：仅同一候选当前轮 CI 与 AB 均通过后提交；发布同一工件到 `jp-multi-cli`、环境 `jp-multi-release`、策略 `canary`。
- 本地：复跑 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（报告实测覆盖率、不设阈值）、`make build`、`make test`。

## 3. 计划修改明细

- R-013：标题扩展为「本地 review、UT、构建与覆盖率并执行完整 CI/AB/CD 验证」，描述纳入 make build/make test 与 dev_sim CI/AB/CD；source 追加 turn 9。
- A-013：criteria/verification 扩展，纳入 make build/make test 与 CI/AB/CD 成功终态证据。
- 对账：T-030..T-034 由 pending → implemented（implement + ci_test turn 8 已 succeeded）。
- 新增 TODO：T-035（完整 CI）、T-036（AB）、T-037（CD），均 pending、挂接 R-013/A-013。
- 依赖：D-003 更新为 turn 9 全量 CI 范围；新增 D-004（AB/CD 门禁，depends_on D-003）。
- 约束：constraints.ci compile/deploy/functional_test → required，新增 local_build_required=true、build_commands（make build/make test）、deploy_env/suite/service；constraints.ab_required/cd_required → true，新增 ab/cd 参数对象与 ab_cd_note。
- 顶层：ab_required=true、cd_required=true；invalidated_nodes=[ci_test, ab_validate, cd_release]。

## 4. 五项门禁自检

- requirements_complete：passed（需求未增删；验证约束正确应用）。
- acceptance_traceable：passed（A↔R 一一对应；A-013 扩展）。
- todos_traceable：passed（T-030..T-034 对账 implemented；T-035..T-037 挂接齐全、无环）。
- dependencies_valid：passed（D-001..D-004 可执行、无环）。
- policy_preserved：passed（source_scope/protected_paths 不变；coverage_threshold=null；ab/cd 布尔按需为 true）。

## 5. 结论

五项门禁全部通过。plan_action=updated，业务主计划与原日志已保存；invalidated_nodes=[ci_test, ab_validate, cd_release] 供 Router 继续调度（implement 证据仍有效，无需重跑）。最后发布固定 result.json：conclusion=succeeded、ab_required=true、cd_required=true。
