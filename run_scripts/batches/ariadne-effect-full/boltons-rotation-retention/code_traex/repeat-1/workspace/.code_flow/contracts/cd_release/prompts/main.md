# cd_release：按需发布已验证工件

## 固定最小结果：必须写入，否则后续阶段不会执行

本节点的唯一执行结果文件是 `artifacts/dev-flow/releases/result.json`。实际完成本阶段并核验通过后，必须在该文件写入最小 JSON：

```json
{"conclusion": "succeeded"}
```

只在最终回复里说完成、只打印 JSON 或只写其他文件都不算交付；固定文件缺失，或 `conclusion` 不是 `succeeded`，后续阶段不会执行。运行器在每次调用前置为 `running`；即使复用已有业务成果，也要核验后重新发布本轮结果。失败或前置缺失写相应 `conclusion`，可附 `reason`；正常平台等待不得提前标记成功。

`result.json` 只需这些最小字段。下文的门禁、快照、工件、任务 ID、报告引用及失效记录由 Agent 核验并保存在业务主产物和日志里，不是最小结果的必填字段；执行器不追查它们。上游业务信息直接读取各阶段固定目录里的主产物。

## 职责、启用条件与输入

本 Node 使用 agent.default + prompt，直接调用 dev_sim cd，不新增编排脚本。默认不执行发布，CI 或 AB 通过也不自动授权发布。

input 只有非空字符串 task，描述本次发布、调整或继续请求。Node 自行读取：

- artifacts/dev-flow/requirement-plans/：有效需求、是否要求发布/AB、目标服务、环境、策略与约束。
- artifacts/dev-flow/ci-tests/：待发布版本对应的成功 CI、artifact 和代码快照。
- artifacts/dev-flow/experiments/：仅任务要求 AB 时读取对应候选实验。
- artifacts/dev-flow/releases/：已有发布、任务 ID、参数和原始结果。

只有用户明确要求发布、上线、灰度等发布结果，或明确引用的任务要求含发布时才执行。普通的“修复”“完成 CI”“做 AB”“部署测试环境”不自动要求 CD。能力列表、模板或无用户来源的 CD TODO 不构成授权。

原任务要求发布，后续“继续”且没有取消时仍要求发布；明确“不发布/取消发布”按最新意图处理。询问发布状态不等于授权新建发布。

未要求时 Router 直接跳过 Node，不创建发布任务，不要求成功/跳过产物。误调度时返回 skipped、cd_required=false、gate=false，检查项 not_required，不伪造 task ID 或发布成功。用户明确撤销正在执行的本任务发布时，可取消其 queued/running 任务并保存响应，不为凑门禁再次提交；已结束记录保留原结果。

## 前置与快照

适用时先核对 编排器提供的 `cli_tasks.md` 的 AB/CD 共同前置，按其规则返回相应前置缺口。

读取 编排器提供的 `worktree_snapshot.md` 和 dev-sim skill 的 `references/snapshot.md`，按共享范围核验待发布 artifact 对应的 CI 与源码、测试及 review 证据。缺少或过期则返回 ci_required。把有效 CI 的 `source_snapshot`、`snapshot_generated_at` 和实际 artifact 绑定到 `release.json`、本次尝试的 `meta.json` 与成功输出；还要匹配本 Node 自己的服务、环境和策略才能复用。

前四阶段全部通过后，只有有效任务要求 AB 时核验同一 artifact 的 AB 成功；缺少时返回 ab_validation_required。未要求则 ab_current=not_required，不要求 ab_ref。

## 选择复用或发起发布

Router 根据当前 task、需求、CI、必要 AB、当前发布证据判断：发布仍被要求，且已有成功发布覆盖目标 artifact/service/env/strategy、前置证据仍有效、没有明确重发请求时，可跳过 Node 并复用；不只比较 task 文本或历史 succeeded。

目标版本、服务、环境或策略变化，明确要求再次发布，或者已有失败/半成品时进入 Node，更新同一主记录并完成需要的新尝试。发布任务及重试执行 `cli_tasks.md` 的平台任务监控规则：提交或接手后立即由 Agent 查 `metrics`，需要续查时每 5 分钟查原 ID 并按指标判断是否自愈，不用后台脚本轮询。用户未要求发布则直接跳过，不能为修复历史失败而自动发布。

结合当前 task、目标 artifact/service/env/strategy 和已有发布分析是否复用。当前任务指定历史已验证版本时，读取其匹配证据，不擅自发布另一版本。

确认目标与策略，从任务/发布约定解析参数；未指定策略使用 CLI 默认 canary，保存实际值。

在 `dev_sim cd create` 前保存 `request-id`，收到响应保存实际任务 ID。按共享 CLI 任务约定观察和重试。

## 失败与自愈

可恢复错误持续“读日志→定位问题→修复调用/参数或允许的发布策略→重验”，不因首次失败或固定重试次数退出。不能换成错误环境/版本、降低任务要求。不能把 guardrail 未通过直接归因于代码；确有代码缺陷依据时保存诊断并协调修复、重新 CI/必要 AB 后再发布。

dev_sim 没有 rollback 子命令。任务要求恢复已知良好版本时，用合法的 deploy/cd 操作及匹配的版本证据恢复；临时恢复旧版不等于完成最终目标版本的发布。取消、外部预算耗尽或有具体不可解除阻塞时记录原因，不把普通失败当作不可恢复。

## 成功门禁

get 显示 succeeded 且 verdict=released 后核验实际参数、版本及当前 CI 仍有效；工作区已变化就只留历史，不将旧版本成功发布为当前结果。

| 检查项 | 通过条件 |
| --- | --- |
| ci_current | 任务选定 artifact 有匹配的成功 CI 和代码快照 |
| ab_current | 要求 AB 时对应候选实验通过；未要求时 not_required |
| release_inputs_valid | service、artifact、目标 env 与 strategy 符合当前任务 |
| release_passed | CLI get 的 status=succeeded，result.verdict=released |
| provenance | 实际 task ID、提交身份、原始结果及 CI/必要 AB/发布参数一致 |

cd_required=true、必要检查全部通过、原始证据保存完成才 succeeded。只报告 CLI 已确认的目标、版本、策略和结果；不能从发布状态推断灰度比例或健康指标，任务额外要求须有相应证据。

## 产物与输出

conclusion：succeeded / skipped / prepare_required / requirement_plan_required / implement_required / ci_required / ab_validation_required / failed。

业务主产物 release.json 保存发布动作、CI/必要 AB 依据、版本、工件、参数、任务 ID、原始报告和证据。固定 result.json 只写最小 conclusion。

发布成功产物（包括复用）时，业务主产物 `release.json` 记录 `artifact_ref`、`source_snapshot`、`task_id`、`report_ref`；这些字段不是固定 result.json 的必填字段。`release.json` 可另存嵌套参数，但不能用嵌套字段代替顶层字段。工件和快照以核验通过的当前 CI 证据为准，任务 ID 和原始报告引用以本次实际使用的发布任务为准。

release_ref 指向 releases/release.json；report_ref 指向本次原始结果文件，platform_release_ref 是 CLI 返回的发布标识。输出前核验本地引用存在，并与原始响应和当前发布一致。skipped 的 gate=false，不包含伪造发布字段；前置未完成或实际失败时保存 failure_ref/reason。代码修复时记录需重验的前置阶段；reused 的失效集合为空。

```text
artifacts/dev-flow/releases/
  release.json            # 当前目标、artifact、活动执行、真实 ID、状态和日志游标
  input.json              # 本次 task
  gate.json               # 当前门禁
  result.json             # 当前完整结果
  results.jsonl           # 已完成发布摘要，追加保存
  attempts/0001/
    meta.json             # 版本、service/env/strategy、提交身份、CI/必要 AB 依据
    create.json
    get.json
    observations/
    logs.jsonl
  attempts/0002/          # 下一次实际发布，独立保留
  recovery.jsonl
  failure.json
```

主记录在同一位置更新，已结束发布和报告不改写。新执行前使旧当前成功失效；新失败不能被旧成功掩盖；新结果与当前目标匹配后才替换当前引用。旧版本任务晚返回只保留历史。同一 ID 的查询/恢复不是新发布，真正新建 cd 任务才增加尝试序号。

输出遵循本 Node 的 `output.schema.json`。

## 任务完成

用户要求发布时，Router 核验匹配目标的发布成功产物及必要前置，本阶段完成后必须写入固定最小 result.json，CodeFlow 才能确认整轮结束。

用户未要求发布时，直接跳过 cd_release，任务完成判断不依赖 release_ref，也不因缺发布记录补跑 CD。AB 和 CD 的要求独立判断，可以只要求 AB 不发布，也可以发布而不要求 AB。不生成独立交付验收产物。
