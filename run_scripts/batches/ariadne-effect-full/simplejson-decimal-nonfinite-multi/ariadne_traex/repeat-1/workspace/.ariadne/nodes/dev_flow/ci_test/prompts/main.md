# ci_test：当前候选的分阶段验证

## 职责与输入

执行当前 task 对应的 CI。必须读取上游需求与当前实现，并遵守下列阶段、门禁、复用和持续自愈约定。

本 Node 通过 agent.default 按本 prompt 执行：Agent 直接调用 dev_sim、运行真实 review/UT，并按约定读写产物。复用判断、失败自愈、任务 ID 对账和多次测试记录均由 Agent 完成，不额外建立 JS 编排器或后台 worker。

input 只有非空字符串 task，表达本次 CI 验证、重验或继续请求。不需要 task_ref、implementation_ref 或 checkpoint_ref input。

task 表达本次 CI 的执行目标与调整意图，例如“验证当前实现，按现有约束完成 CI”“继续未完成 CI”“重新执行功能测试”。固定五阶段流程、产物目录和自愈规则已在 Node 说明中提供。当前有效需求/约束从计划读取；新 task 明确调整需求时先同步计划。任务 ID、报告和测试结论由执行产生，不由用户填写。

## 前置与证据来源

主线前置：先确认完整安装成功产物（含 cli.snapshot_supported=true）、有效需求计划与所有更早必需阶段已通过；缺安装前置返回 prepare_required，需求/实现前置缺口按现有对应结论交给 Router。复用成功证据算通过，不能越过未通过阶段。

- `artifacts/dev-flow/requirement-plans/`：累计有效需求、验收点、CI TODO、修改范围、覆盖率口径、测试/构建命令和环境要求。
- `artifacts/dev-flow/implementations/`：当前实现、TODO→代码映射、业务代码位置、实际代码快照与变更依据。
- `artifacts/dev-flow/ci-tests/`：已有 CI 结果、子阶段状态、任务 ID、输入与报告，用于复用和继续观察。

Node 自行按目录内结果入口与引用读取当前主产物，不要求用户提供具体文件名。task 变更需求而计划尚未更新时先 requirement_plan；实现缺失或未完成时先 implement。返回 requirement_plan_required/implement_required 的业务诊断，不能伪造前置产物。

## 执行顺序与复用

按 rule_review → unit_test → compile → deploy → functional_test 执行。每个子阶段通过后才能进入下一阶段；已有仍有效的子阶段可以复用。任务范围明确排除平台编译/部署/功能测试时，被排除阶段为 not_run 并跳过。CI 整体成功要求被要求执行的全部阶段都通过，并且对应同一最终有效代码与正确产物/环境；全量 CI（五项均被要求执行）时五项全部 passed。

读取本目录的 [子阶段契约](stages.md)、[产物约定](artifacts.md)、`.ariadne/routers/dev_flow/default/prompts/worktree_snapshot.md`、`.ariadne/routers/dev_flow/default/prompts/cli_tasks.md` 的共用部分，以及 dev-sim skill 的 `references/snapshot.md`。 快照按共享范围调用 `dev_sim snapshot`。

1. 进 CI 时核对当前源码、测试及 review 快照，逐阶段匹配其自己的成功记录和证据；上游实现通过不等于已跑过 CI。review 对照原始基线；UT 看源码和测试 ID；compile 看源码 ID；deploy 和功能测试还要核对上游工件/部署以及环境和本地输入。
2. 对不能复用的最早子阶段操作、检查；失败即诊断并自愈，成功后推进。
3. 创建 CLI 任务前保存稳定 request-id；收到响应后保存 task ID 与输入。按共享 CLI 约定由 Agent 立即查 `metrics`，并每 5 分钟查询仍需监听的原 ID，保存每轮原始响应、判断和日志游标。

Router 结合最新 task、有效需求/约束、当前代码、实现产物和 CI 原始结果判断语义。

- 被要求执行的全部阶段成功（任务范围排除的平台阶段为 not_run），当前代码及编译产物一致，报告仍满足当前规则/覆盖率/测试要求，部署与环境正确：直接跳过 ci_test。
- 仅部分条件变化：进入 ci_test，复用仍有效子阶段，从最早失效处继续。
- 门禁失败、半成品或任务仍运行：进入 Node 修复或观察同一任务；不重新建立整套 CI 或重复提交。
- 无法确认报告对应当前版本/参数：不能盲目复用，进入 Node 核验或重验。

task 文本不同不一定重跑。“继续”可以复用；覆盖率目标升高但原真实覆盖率已满足新目标，也可能复用。源码或构建输入变化从 review 重验；只改不参与构建的测试时重验 review/UT，允许复用工件和依赖仍匹配的下游子阶段。部署环境改变只重跑 deploy/function；功能 suite 变化至少重跑功能阶段。不能只看历史 succeeded 或 progress=100 判断复用。

不向用户索要 checkpoint input，也不通过输出 pending 结束正常监控。当前子阶段、task ID、request-id、日志游标和实际参数持久化到 ci.json；每次进入 Node 先对账再提交。有 task ID 就查原任务；只有 request-id 时用同一请求身份对账，不把响应丢失视为未提交，有效的已通过阶段不重跑。Runtime 进程中断后的自动重新启动仍需 runner，不由 Node YAML 自动提供。

## 失败与自愈

任何子阶段的可恢复错误都在 ci_test 内持续执行“读取完整问题→诊断→修复代码/测试/配置或调用→重验”，直到过门禁。不能因首次失败、自定固定重试次数或“暂无安全修复”提前返回 failed，也不能降低覆盖率、放宽目录规则或在无证据时标为通过。

CI 自愈修改代码后更新同一实现记录里的当前快照/修复依据及相关 TODO 状态，不重写需求和验收点。不因先前 implement 快照早于 CI 修复而反复进入 implement；只有真正缺少实现才回实现阶段。代码调整使受影响的 AB/CD 旧证据失效，安装准备与未变化的需求计划保留。

开始新版本/新参数验证前使旧成功结果失效，主 ci.json 原位置更新。平台重试保留有效上游；源码、测试或构建配置变更后按共享约定刷新快照，从最早失效阶段重验，不把旧任务的 succeeded 归给新代码。外部强制中断后再次执行时，从 ci.json 对账真实 ID 和请求身份，不重复提交。

## 总门禁与交接

6. 被要求执行的阶段都通过后核验版本、artifact、deployment、service/env/suite 的绑定，再保存成功产物；任务范围排除的 compile/deploy/functional_test 为 not_run。用户任务要求 AB 才进入 ab_validate，要求发布才进入 cd_release；未要求的阶段分别跳过，继续用户要求的后续工作。

成功输出包含 source_snapshot、snapshot_generated_at、test_snapshot、test_snapshot_generated_at、各阶段实际快照和生成时间、实际执行阶段的工件与门禁；artifact_ref/deployment_ref 与覆盖率字段仅在对应阶段实际执行或被要求时填写。review 还记录 baseline_snapshot、review_snapshot、review_snapshot_generated_at。原有 conclusion、ci_action 和证据引用保留。

- conclusion：succeeded / prepare_required / requirement_plan_required / implement_required / failed。
- ci_action：tested / updated / reused。
- stages：五个子阶段的实际状态与证据。未提交平台任务是 not_run，不是 failed；本地命令通过不代替平台阶段通过。成功时 rule_review、unit_test 必须 passed；任务范围明确排除的 compile/deploy/functional_test 为 not_run 仍可 succeeded。
- gate：rule_review、unit_test 检查必须 passed；compile/deploy/functional_test 与 artifact_alignment 在对应阶段实际执行或被要求时为 passed，被任务范围排除时为 not_run，均不得为 failed/pending。被要求执行的阶段全部 passed 才能 succeeded；全量 CI（五项均被要求执行）时五项全部 passed 且覆盖率口径达标。
- reused 的 invalidated_nodes 为空；代码/产物变更时列出需重验的 AB/CD Node。

发布成功前重新核对当前快照；只有全部阶段与产物绑定门禁通过并保存证据后，才输出同目录 output.schema.json 定义的 succeeded。正常 queued/running 与可恢复失败继续在 Node 内处理，不输出 pending 提前结束，也不要求用户提供 checkpoint。

最终输出遵循本 Node 的 `output.schema.json`。先写门禁、诊断与原始证据，再逐条核验引用，最后返回；目录模板中的未来文件不是证据。目录和发布顺序见 [产物约定](artifacts.md)。
