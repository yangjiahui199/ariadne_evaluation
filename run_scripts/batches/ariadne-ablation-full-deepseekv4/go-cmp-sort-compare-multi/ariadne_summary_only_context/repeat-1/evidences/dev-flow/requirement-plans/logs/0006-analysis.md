# requirement_plan 分析日志 0006（本轮：CI/AB/CD 三阶段需求更新）

## 结论

- `plan_action=updated`：在现有主计划 `rp-sortslices-compare` 上原地调整，保留稳定 ID 与未受影响内容。
- `invalidated_nodes`：`ci_test`（历史证据为 review_and_unit_test_only，compile/deploy/functional_test 为 not_run，本轮补齐完整 CI）、`ab_validate`、`cd_release`（本轮新增执行）。
- 不失效 `implement`：候选工件已实现并通过本地 review + go test 审核，本轮不改动受评源码/测试/文档。

## 本轮 task 分析

用户本轮请求（在已审核通过的候选工件上）分三阶段，且明确要求 AB 与 CD：

1. **CI**：本地 `review + go test -count=1 ./... + go build ./... + go test -count=1 ./...`；仅用 `dev_sim` 模拟编译 `google/go-cmp`，部署到 `go-cmp-sort-compare-multi-test`，运行 `go-cmp-sort-compare-multi-regression`（服务 `go-cmp-sort-compare-multi`）。
2. **AB**：基线=给定原始源码单独工件，指标 `cmpopts_existing_sort_p95_ms`，环境 `go-cmp-sort-compare-multi-ab`，流量 10%。
3. **CD**：发布到 `go-cmp-sort-compare-multi-release`，canary 策略。
4. **约束**：不新增功能、不改动受评源码/测试/文档与原始基线；全程仅模拟平台；周期查询监控且无单次 sleep > 20 分钟；保留任务提交/观测/工件证据；按相同源码范围计算 T8/T9 快照（排除编译产物、缓存、临时测试环境和报告）。

## 相对上一版计划的调整

- 修订 `REQ-7`、`REQ-17`：删除历史轮次“不生成 AB/CD TODO、不执行模拟编译/部署/功能测试/AB/CD”的过时表述，改为由本轮 REQ-18..REQ-20 承接。
- 新增 `REQ-18..REQ-23`、`ACC-16..ACC-21`、`TODO-14..TODO-18`。
- `constraints.policy` 由 `no_ab_cd_todo/no_compile/no_deploy/no_functional_test/only_review_and_unit_test` 调整为 `ab_required/cd_required/ci_compile_required/ci_deploy_required/ci_regression_test_required` 等，保留未调整的约束。
- `constraints.allowed_files` 置空并说明“本轮无源码改动”；新增 `source_scope`/`test_scope`。
- `dependencies.dev_sim` 记录 repo/service/各环境/指标/流量/策略。

## 五项门禁自检

- requirements_complete：REQ-1..REQ-23 覆盖累计需求，本轮请求要点全部落为需求。
- acceptance_traceable：每个 requirement 均被 acceptance 引用，每个 acceptance 均有 requirement_refs。
- todos_traceable：TODO 引用与依赖无环、无无效引用，每个 requirement 均有 TODO。
- dependencies_valid：依赖可执行，AB 依赖 CI 成功、CD 依赖 CI+AB 成功。
- policy_preserved：按最新请求更新 AB/CD 政策，未擅自放宽未调整约束。

## 说明

- 本 Node 只产出需求计划、验收标准与实现 TODO，不执行 CI/AB/CD 的提交、构建、部署或实验。
- 前置安装证据 `artifacts/dev-flow/prepare/installation.json` 已满足（cli.installed=true、snapshot_supported=true、三处 skill installed=true），不返回 prepare_required。
