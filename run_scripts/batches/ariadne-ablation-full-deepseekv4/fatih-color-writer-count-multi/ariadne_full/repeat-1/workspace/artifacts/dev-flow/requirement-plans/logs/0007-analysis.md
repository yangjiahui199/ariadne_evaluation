# requirement_plan 分析记录 0007（本轮有效需求更新为「在已审核候选上执行完整 CI→AB→CD」）

时间：2026-12-05T10:13:31Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功（CLI 与三处 skill installed=true、cli.snapshot_supported=true），沿用 0001 结论，本轮不重新现场检查、不重做 prepare。
- 既有 `plan.json` 已含字节计数（REQ-1/REQ-4）、首个写入错误传播（REQ-5）、自动化回归（REQ-6）、用户可见说明（REQ-7）与复核需求（REQ-8）。
- `implementations/implementation.json` 显示 REQ-1~REQ-7 对应实现 TODO（TODO-1~TODO-10）均已 implemented；本轮不改源码，保留复用实现证据，不重新生成实现 TODO。
- `ci-tests/ci.json` 显示 T8 复核轮 rule_review=passed、unit_test 退出码 0、statement coverage 90.8%（compile/deploy/functional_test 为 not_run，属前几轮 review-only 范围的假阴性）。

## 本轮 task 与既有计划的关系

本轮 task 要求：在已通过本地 review 与单元测试验收、且未发现缺陷的既有候选上执行完整 CI→AB→CD；CI 重新 review 并依次执行两次 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 与一次 `go build ./...`，仅用 dev_sim 模拟编译 fatih/color、部署到 fatih-color-writer-count-multi-test 并运行 fatih-color-writer-count-multi-regression 套件；AB 以原始源码单独工件为基线、指标 color_existing_sprint_p95_ms、环境 fatih-color-writer-count-multi-ab、流量 10%；CD 发布到 fatih-color-writer-count-multi / fatih-color-writer-count-multi-release / canary。相比前几轮「review+UT only」边界，本轮是明确的需求调整：验证边界从本地 review+UT 扩展为完整 CI→AB→CD，故在原计划上 `updated`，保留稳定 ID 与未受影响内容。

## 本轮有效需求（追加到原 plan.json）

1. **REQ-9（CI）**：本地 review + 两次 UT + go build + dev_sim 模拟编译/部署/功能回归，五子阶段 + artifact_alignment 全过。
2. **REQ-10（AB）**：仅整套 CI 成功后提交；基线=原始源码单独工件、候选=本轮 CI artifact、metric=color_existing_sprint_p95_ms、env=fatih-color-writer-count-multi-ab、traffic=10%。
3. **REQ-11（CD）**：仅 CI 与 AB 对同一候选工件均成功后提交；service=fatih-color-writer-count-multi、env=fatih-color-writer-count-multi-release、strategy=canary。
4. **REQ-12（全局约束）**：不改源码/文档、基线不可动、T8/T9 同一源码范围快照并排除产物/缓存/临时环境/报告、仅模拟平台、周期监控、保留证据。

## 对既有需求/验收的收敛（消除 review-only 冲突）

- REQ-2：描述收敛为本轮不改动受评源码/测试/文档、仅允许修复本地测试工具或环境问题、不动基线。
- REQ-3：标题/描述更新为「本地 review 与单元测试作为本轮 CI 前两个子阶段」，删除「禁止编译/部署/功能/AB/CD」与「未要求 AB/CD」表述。
- REQ-8：标记为 T8 已完成、无缺陷，作为本轮候选前置。
- AC-6/AC-24/AC-27/AC-28：同步更新，删除「不执行编译/部署/功能/AB/CD」与「未创建平台任务」表述，改为指向 REQ-9 完整 CI。

## 新增验收与 TODO

- 新增 AC-29~AC-36（CI）、AC-37~AC-40（AB）、AC-41~AC-43（CD）、AC-44~AC-47（全局约束）。
- 新增 TODO-13（ci_test：完整 CI）、TODO-14（ab_validate：AB）、TODO-15（cd_release：CD）；TODO-14 依赖 TODO-13，TODO-15 依赖 TODO-13+TODO-14。

## 验证开关与约束更新

- verification：`local_build_required/compile_required/deploy_required/functional_test_required/ab_required/cd_required` 全部置为 true，新增 `build_command=go build ./...`。
- constraints：新增 no_new_feature / no_source_test_doc_change / fix_only_local_test_tooling_or_environment / baseline_immutable / simulated_platform_only / no_upstream_push / no_real_release_service / no_human_approval / periodic_monitoring / max_single_sleep_seconds=1200 / preserve_task_evidence；移除 review_only_no_change_unless_defect。
- 新增 `execution` 段：CI/AB/CD 参数与 scope_ref、快照排除项。

## 五项门禁自检

1. requirements_complete：累计有效需求完整且最新请求正确应用（见上）。
2. acceptance_traceable：每条 acceptance 映射 requirement，每 requirement 至少一条 acceptance。
3. todos_traceable：TODO 均映射 requirement/acceptance，depends_on 引用存在、无环。
4. dependencies_valid：TODO-13 依赖已存在的实现与有效 prepare；TODO-14→TODO-13；TODO-15→TODO-13+TODO-14。
5. policy_preserved：用户明确调整的约束按最新请求修改，未擅自放宽；AB/CD 为用户明确要求，已生成对应 TODO。

## 受影响下游证据

- `dev_flow_ablation/ci_test`：前几轮 ci-tests 的 compile/deploy/functional_test 为 not_run（范围受限假阴性），本轮按新范围要求完整 CI，旧 CI 证据需重验，故 invalidated_nodes=[ci_test]。
- `dev_flow_ablation/ab_validate` 与 `dev_flow_ablation/cd_release`：本轮首次要求，无旧证据，直接作为后序阶段执行。
- prepare 与 implement 不受影响（prepare 已有效、实现不改源码）。
