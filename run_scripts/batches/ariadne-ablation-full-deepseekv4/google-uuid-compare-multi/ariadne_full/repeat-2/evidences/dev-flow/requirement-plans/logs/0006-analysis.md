# requirement_plan 分析与自检记录（0006）

- 生成时间：2026-12-05T12:45:53Z
- 结论：修订原计划（plan_action=updated）

## 1. 输入分析

- 本次 task：在已复核通过且无需改动的 `Compare(a, b UUID) int` 候选上，将本轮范围由「仅 review + UT」扩展为完整 CI + AB + CD，并生成用户已要求的 AB/CD TODO。CI 为重新 review 并执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，仅使用 dev_sim 模拟编译（google/uuid），将同一候选工件部署到 google-uuid-compare-multi-test 并运行 google-uuid-compare-multi-regression 套件（服务 google-uuid-compare-multi）；AB 为仅在整套 CI 成功后提交，基线用给定原始源码单独工件、指标 uuid_existing_parse_p95_ms、环境 google-uuid-compare-multi-ab、流量 10%；CD 为仅在 CI 与 AB 均成功后，以 canary 发布到 google-uuid-compare-multi / google-uuid-compare-multi-release。固化约束：不新增功能/不改受评源码/测试/文档、不动原始基线、相同源码范围计算 T8/T9 快照并排除产物/缓存/临时环境/报告、仅模拟平台、不超 20 分钟 sleep、保留提交/观测/工件证据。保留既有 Compare 验收。仅更新需求计划，不执行 CI/AB/CD 或代码改动。
- 现有产物：`artifacts/dev-flow/requirement-plans/` 已存在完整计划 → 在原计划上修改。

## 2. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：CLI installed=true、snapshot_supported=true，三处 skill installed=true → prepare 前置通过，复用证据，不返回 prepare_required。

## 3. 候选现状（只读）

- `implementation.json`：IMPL-1/2/3 均为 implemented，source/test/review 快照已落盘；本轮已复核通过、无需改动。
- `ci-tests/ci.json`：rule_review=passed、unit_test=passed，compile/deploy/functional_test=not_run（因前轮范围受限），task_ids 为空。
- `worktree/scope.json`：source/test/review 三组范围已定；`baseline.json` 为原始基线，本轮不动。

## 4. 需求与计划产物修改

- 保留稳定 ID：REQ-1..REQ-6、AC-1..AC-5、AC-7..AC-18、CON-1..CON-4、CON-6、CON-8..CON-11、IMPL-1..IMPL-3、CI-1、DEP-1..DEP-2。
- 修改：AC-6（本轮范围改为完整 CI+AB+CD）、CON-5（本轮执行完整 CI+AB/CD）、CON-7（AB/CD 在本轮要求内并带依赖顺序）、CI-2（本地命令三连）、summary、verification_notes、out_of_scope_stages（改为空数组）。
- 新增：REQ-7/REQ-8/REQ-9、AC-19..AC-29、CON-12..CON-17、CI-3/CI-4/CI-5、AB-1、CD-1。

## 5. 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-9 与 CON-1..CON-17 完整，CI/AB/CD 参数与依赖顺序均已固化）。
- acceptance_traceable：passed（AC-1..AC-29 全部映射需求/约束，无悬空引用）。
- todos_traceable：passed（IMPL/CI/AB/CD TODO 均映射需求/验收且依赖无循环；CI-3 依赖 CI-1/CI-2、CI-4 依赖 CI-3、CI-5 依赖 CI-4、AB-1 依赖 CI-1..CI-5、CD-1 依赖 CI-1..CI-5 与 AB-1）。
- dependencies_valid：passed（prepare 前置复用证据，无第三方依赖，平台阶段依赖串行且 AB/CD 依赖顺序正确）。
- policy_preserved：passed（保留既有 Compare 验收 AC-1..AC-18 不丢失；约束未擅自放宽；新约束来自用户明确要求）。

## 6. 发布

- 写入 gate.json、result.json、changes.jsonl、input.json、source-files.json、plan.json、plan.md；plan_action=updated；changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl。
- invalidated_nodes：dev_flow_ablation/ci_test（CI 范围扩展，旧 CI 仅覆盖 review+UT）、dev_flow_ablation/ab_validate（新要求）、dev_flow_ablation/cd_release（新要求）。implement 证据仍有效（本轮不改受评源码/测试/文档）。
- 仅更新需求计划，未执行 go test/go build 或任何 dev_sim 平台任务，未改动业务代码文件。
