# requirement_plan 分析与门禁记录（2026-12-05T12:57:59Z）

## 本次调用判断

- 现有计划 `plan.json`（plan_id=uuid-compare-lexicographic）已存在且最新门禁通过；本次 task 是在已通过本地 review 的最新候选上把完整模拟平台交付流程（CI/AB/CD）固化为可追踪需求与 TODO，并失效下游四个 Node 待重跑。语义上是对既有计划的扩展（范围从「仅 review+UT」扩为「完整五阶段 CI + AB + CD」），故判定为 `updated`（修改原计划），非 `reused`、非 `created`。

## 前置核验

- 主线安装前置 `artifacts/dev-flow/prepare/installation.json` 已存在且 `conclusion=succeeded`、`cli.installed=true`、`cli.snapshot_supported=true`（版本 0.2.9）、三处 skill `installed=true`。按 Node 约定「已有该证据时不重新现场检查」，DEP-PREP-1 保留有效。

## 本次修改内容

- 新增需求：REQ-7（完整五阶段 CI + artifact_alignment）、REQ-8（AB，仅整套 CI 成功后提交）、REQ-9（CD，仅 CI 与 AB 均成功后提交）。
- 新增验收：AC-31..AC-35（CI）、AC-36..AC-39（AB）、AC-40..AC-42（CD）。
- 新增 TODO：TODO-IMPL-4（候选已定稿，仅核验并记录快照/基线）、TODO-CI-4（完整五阶段 CI + artifact_alignment）、TODO-AB-1、TODO-CD-1；TODO-CI-3 修订为「在完整 CI 的 rule_review 与 unit_test 阶段核验」。
- 约束修订：CON-5（范围扩为完整交付流程，仅模拟平台）、CON-10（复核在完整 CI 中核验）；新增 CON-11..CON-14（不改受评源码/测试/文档、快照排除生成物、仅模拟平台、周期监控单次 sleep≤20 分钟并保留证据）。
- scope 修订：`ci_scope` 扩为五子阶段、`excluded_stages` 清空、新增 `delivery`（CI/AB/CD 平台参数）。
- `business.implementation_note` 追加本轮说明；`updated_at` 更新为 2026-12-05T12:57:59Z。

## 门禁自检

- requirements_complete=passed：REQ-7/8/9 完整映射本轮 task 的 CI/AB/CD 要求与需保留约束；REQ-1..REQ-6 保留不变。
- acceptance_traceable=passed：AC-31..AC-42 均带 requirement_ids，逐条可追溯。
- todos_traceable=passed：10 条 TODO 均带 requirement_ids/acceptance_ids/depends_on/completion_condition，依赖链可执行无环；AB/CD TODO 由本轮用户明确要求生成。
- dependencies_valid=passed：DEP-ENV-1/DEP-PKG-1/DEP-PREP-1 保留有效，交付流程仅用 dev_sim 模拟平台。
- policy_preserved=passed：未放松既有约束；CON-5/CON-10 按用户明确调整修订，其余保留。

## 失效声明

- invalidated_nodes = implement / ci_test / ab_validate / cd_release（四个下游 Node 待重跑）。本轮仅修订需求计划与验收标准，未执行下游 CI/AB/CD，未做任何实现变更，未运行 go build / dev_sim 平台任务。
