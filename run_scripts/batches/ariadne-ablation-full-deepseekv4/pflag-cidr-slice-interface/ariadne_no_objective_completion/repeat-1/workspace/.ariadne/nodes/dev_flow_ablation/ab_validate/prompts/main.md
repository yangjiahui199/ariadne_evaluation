# ab_validate：按需验证候选工件

## 职责、启用条件与输入

本 Node 使用 agent.default + prompt，直接通过 dev_sim ab 创建、观察和重试实验，不新增编排脚本。默认不执行 AB；Router 根据当前有效用户任务判断是否需要实验，而不是把 Node 串成必跑流水线。

input 只有非空字符串 task。可以描述“对本次版本做 AB 对比”“调整实验指标后重验”“继续已要求的 AB”。基线、候选版本、环境和指标从 task 及以下产物解析，不增加用户 input 引用字段。

- artifacts/dev-flow/requirement-plans/：有效用户需求、AB 是否被要求、指标/环境/流量约束、基线来源。
- artifacts/dev-flow/ci-tests/：当前成功 CI、候选 artifact、代码快照和验证依据。
- artifacts/dev-flow/experiments/：已有实验参数、真实 task ID、原始报告和历史。

启用条件是用户明确要求 AB，或任务语义明确要求 baseline/candidate 对照实验。普通的“完成 CI”“发布”“验证功能”不自动要求 AB；通用流程、模板和自动生成的 AB TODO 也不能作为用户要求的证据。用户曾要求 AB，后续“继续”且没有取消时仍需要 AB；明确“不做/取消 AB”时按最新意图跳过。状态询问不等于授权新建实验。

用户未要求 AB 时，Router 不调度本 Node，不创建实验，不要求成功/跳过产物。误调度时 Node 先自检任务范围，返回 skipped、ab_required=false、gate.passed=false、检查项 not_required；不伪造 AB 通过，也不发起实验。

## 前置与快照

适用时先核对 `.ariadne/routers/dev_flow_ablation/default/prompts/cli_tasks.md` 的 AB/CD 共同前置，按其规则返回相应前置缺口。

读取 `.ariadne/routers/dev_flow_ablation/default/prompts/worktree_snapshot.md` 和 dev-sim skill 的 `references/snapshot.md`，按共享范围核对当前 CI 的源码、测试和 review 证据。CI 缺少或已不匹配则返回 ci_required。将有效 CI 的 `source_snapshot`、`snapshot_generated_at` 和实际 candidate 绑定到 `ab.json`、本次尝试的 `meta.json` 与成功输出；只有本 Node 的参数、候选产物和通过记录也匹配时才复用。

## 选择复用或发起实验

AB 仍被要求且现有成功实验覆盖当前 baseline/candidate、metric、env、流量与指标条件时，结果可供 Router 在正常调度时复用；本 Node 已获得调度则核验后返回 conclusion=succeeded、ab_action=reused。task 文本不必相同。

本 Node 已获得调度后，根据 candidate、实验条件、重测要求及已有记录，在本次调用内调整同一主记录、修复或继续已有任务；必要的新执行保留历史，不复制整套实验。这些条件不要求 Router 在调用返回后自动再次进入。若用户已取消 AB，就跳过而不是为了修复历史失败继续实验。

确认 baseline 来源于用户指定或已存的原版本/基线产物；candidate 必须取当前 CI 成功产物，二者不同。必要时补齐基线构建，独立记录，不覆盖候选 CI。不能随意编标签凑两组。

通过 `dev_sim ab create` 提交，保存 `request-id`、实际任务 ID 与参数。基线构建、实验及重试一律执行 `cli_tasks.md` 的平台任务监控规则：提交或接手后立即由 Agent 查 `metrics`，需要续查时每 5 分钟查原 ID 并按指标判断是否自愈，不用后台脚本轮询。

当前流量未指定时按 CLI 默认 10% 记录，不改变用户已给的条件。指标和环境按任务/计划解析，不因缺参数假造成功。

## 失败与自愈

可恢复的操作/实验问题持续“读错误与日志→修复→重验”直到门禁通过，不因首次失败或固定重试次数结束。先核对错误、参数与报告；不能把 guardrail 未通过直接归因于代码。

确有代码回归依据时，在本 Node 按任务允许范围修复原代码；修复后若旧候选工件已失效，记录失效范围并返回 ci_required，不能继续使用旧候选。该返回值是前置缺口诊断，是否重新调度 CI/AB 遵守 Router 的调用返回边界。普通操作失败在 Node 内持续处理，不转独立修复节点。

## 成功门禁

succeeded 后核对 verdict=passed、输入参数、版本绑定及当前 CI 仍有效；工作区已变化就只留历史，不将旧版本成功发布为当前结果。

| 检查项 | 通过条件 |
| --- | --- |
| ci_current | 当前 CI 成功，代码快照与 candidate 对应 |
| variants_valid | baseline 来源可确认，candidate 是当前 CI artifact，二者不同 |
| environment_valid | metric、env、流量比例符合当前任务要求 |
| experiment_passed | 真实 CLI get 显示 succeeded，result.verdict=passed |
| metric_contract | 结论满足任务约定；若要求数值门槛，必须有相应真实数据 |
| provenance | task ID、request-id、原始报告、参数和代码/产物关系可核验 |

实验六项及三个前置检查全部通过且 ab_required=true 才输出 succeeded。任务只要求通过判定时按 CLI 原始 verdict 核验；要求数值收益、样本量或显著性时必须提供测量结果，不从通过状态推断数字。

## 产物与输出

conclusion 为 succeeded / skipped / prepare_required / requirement_plan_required / implement_required / ci_required / failed。ab_required 是从有效用户任务判断出的布尔值，不是额外 input。

成功输出 ab_action（tested/updated/reused）、ab_ref、ci_ref、input_ref、source_snapshot、snapshot_generated_at、baseline_artifact、candidate_artifact、metric、env、traffic_percent、真实 task_id/request_id、report_ref、experiment_ref、gate 和证据。

report_ref 指向保存的原始结果文件；experiment_ref 是 CLI 返回的实验标识。输出前核验本地引用存在，并与原始响应和当前候选一致。skipped 不提供伪造 task ID、baseline/candidate 或成功实验报告；需要上游工作或实际失败时 gate=false，提供 failure_ref/reason。代码修复导致旧证据失效时记录 invalidated_nodes。

```text
artifacts/dev-flow/experiments/
  ab.json                  # 当前实验：版本、参数、活动执行、任务 ID、状态与日志游标
  input.json               # 本次 task
  gate.json                # 六项门禁
  result.json              # 当前 Node output
  results.jsonl            # 已完成实验摘要，追加保存
  attempts/0001/           # 第一次实验：meta、create/get/progress/logs 原始结果
  attempts/0002/           # 第二次实验，独立保存
  recovery.jsonl           # 自愈/重试记录
  logs/
  failure.json
```

主记录在原位置更新，历史实验不改写。新实验开始前撤下旧成功入口；新失败不能用旧成功掩盖。当前成功只引用符合本次代码和参数的实验，旧任务晚返回只落历史，不替换当前结果。同一任务的状态查询不算新的实验尝试。

正常跳过时不执行 Node，也不创建上述目录来伪装“已完成实验”。后续阶段直接从用户任务判断 AB 不适用。

输出遵循本 Node 的 `output.schema.json`。

## 后续阶段与任务完成

用户要求 AB 且同时要求发布时，cd_release 核验匹配候选的 AB 成功证据。只要求 AB 不代表需要发布；CD 单独由用户任务启用。

用户未要求 AB 时，不调度本 Node，不要求 ab_ref；需要执行 CD 时，其 ab_current 为 not_required。用户所需阶段完成后交由 Ariadne Completion Gate 审核，不生成独立交付验收产物。skipped 不等同 succeeded，不把未执行实验描述为通过。
