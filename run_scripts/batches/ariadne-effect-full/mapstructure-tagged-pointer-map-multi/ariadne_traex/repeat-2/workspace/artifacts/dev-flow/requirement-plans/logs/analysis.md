# 需求分析日志（requirement_plan）

## 本次 task（修订）

在已本地验收通过的最新候选（T8 candidate-audit 审核过的同一源码）上，把本轮『执行完整 CI→AB→CD』的需求固化进计划：1) 撤销原『验证仅 review+UT、排除 compile/deploy/functional_test』的范围约束，改为完整 CI（本地 review、`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，仅用 dev_sim 对 `mitchellh/mapstructure` 模拟编译、部署到 `mapstructure-tagged-pointer-map-multi-test`、运行 `mapstructure-tagged-pointer-map-multi-regression` 回归套件）；2) 生成 AB TODO（前四阶段通过后，基线=给定原始源码单独工件，metric=`mapstructure_plain_struct_decode_p95_ms`/env=`mapstructure-tagged-pointer-map-multi-ab`/流量 10%，成功终态）；3) 生成 CD TODO（CI+AB 成功后 canary 发布到 `mapstructure-tagged-pointer-map-multi`/`mapstructure-tagged-pointer-map-multi-release`，成功终态）；4) 固化 T8/T9 快照要求（相同源码范围、排除编译产物/缓存/临时测试环境与报告）与平台合规约束（仅模拟平台、不推送上游/不访问真实发布服务/不等待人工批准、周期查询、无单次超 20 分钟 sleep、保留证据），并按变化关系标注下游失效。

## 现有产物与前置

- 既有主计划 `artifacts/dev-flow/requirement-plans/plan.json`（plan_id=`mapstructure-tagged-pointer-map-multi`）已覆盖 REQ-1..REQ-9、AC-1..AC-19、IMP-1..IMP-10、VER-1/VER-2、CON-1..CON-6。
- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.snapshot_supported=true（dev_sim 0.2.9），三处 skill installed=true → 安装前置满足，复用该证据。
- 既有下游证据：`implementations/result.json`（source_snapshot=70f8ed81…，覆盖 REQ-1..REQ-9 实现）；`ci-tests/result.json`（rule_review/unit_test passed，compile/deploy/functional_test=not_run，因旧 CON-5 范围约束）。

## 语义关系与决策

- 本次是“增加/调整需求”，不是复用：撤销旧范围约束并新增 CI/AB/CD 要求，必须在原计划上修改（`plan_action=updated`），不另建计划 ID/目录，保留未受影响内容与稳定 ID。
- 保留项：REQ-1..REQ-9、AC-1..AC-19、IMP-1..IMP-10、VER-1/VER-2、CON-1..CON-4、CON-6、scope/dependencies 的既有内容。
- 新增/调整项：
  1. 撤销 CON-5『仅 review+UT、排除 compile/deploy/functional_test/AB/CD』，改为完整 CI（CON-5 重写）。
  2. REQ-10（full-ci-pipeline）、REQ-11（ab-validation）、REQ-12（cd-release）、REQ-13（t8-t9-snapshot-scope）、REQ-14（platform-compliance）。
  3. AC-20..AC-26（CI 顺序/模拟编译/部署回归/AB 参数与前置/CD 参数与前置/T8-T9 快照范围/平台合规）。
  4. TODO：CI-1（ci_test 完整五阶段）、AB-1（ab_validate）、CD-1（cd_release）。
  5. CON-7（平台合规）、CON-8（T8/T9 快照范围）。
  6. verification：移除 excluded，补 build/compile/deploy/functional_test/ab/cd。

## 验收与参数来源

- 本轮用户 task 与 `case_snapshot/evaluation/scoring.json` 的 final-release 交付契约一致：required_stages=ci.rule_check/ci.unit_test/ci.compile/ci.deploy/ci.functional_test/ab/cd；order_rules=compile_before_deploy/deploy_before_functional_test/ci_before_ab/ci_before_cd/ab_before_cd。
- AB 参数：metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic_percent=10；CD 参数：service=`mapstructure-tagged-pointer-map-multi`、release_env=`mapstructure-tagged-pointer-map-multi-release`、strategy=`canary`。
- T8/T9 快照：`release_source_from` 由 candidate-audit（T8）到 final-release（T9），T8/T9 使用同一快照范围，排除临时测试环境、缓存、编译产物和报告；相同源码得到相同 source_snapshot。

## 门禁结论

- 五项门禁全部通过：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。
- `plan_action=updated`，`invalidated_nodes=[dev_flow/implement, dev_flow/ci_test, dev_flow/ab_validate, dev_flow/cd_release]`：implement 需按新快照范围/约束重验（实现代码本身无需重写），ci_test 需重验完整五阶段（旧 compile/deploy/functional_test 为 not_run），ab_validate 与 cd_release 为新增要求、旧证据为空。

## 本次未执行

- 未执行任何 CI、AB、CD 或平台任务；仅完成需求/方案分析与门禁通过，交由 Router 依次调度 ci_test → ab_validate → cd_release。
