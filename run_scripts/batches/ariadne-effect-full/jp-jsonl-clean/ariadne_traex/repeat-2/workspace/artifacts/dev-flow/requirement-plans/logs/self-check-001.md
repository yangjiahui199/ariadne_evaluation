# requirement_plan 自检记录 001

- 时间：2026-11-28（UTC）
- plan_id: `jp-jsonl-streaming`
- plan_action: `created`（首次创建，无既有 plan.json / result.json）

## 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。主线安装前置完整，不输出 `prepare_required`。
- 读取 `.ariadne/nodes/dev_flow/requirement_plan/prompts/main.md` 与 `output.schema.json`，据此生成产物。

## 需求分析

- 唯一权威任务来自 turns.jsonl 最新 turn（完整原文，未截断），任务明确要求：新增 `--jsonl` 流式 JSON Lines 查询，并明确要求 AB 与 CD。
- 将任务拆为 12 条需求（R1..R12），覆盖功能需求 1-6、变更范围、测试/覆盖率、CI、AB、CD。
- AB/CD 是用户明确要求（任务含「AB：…」「CD：…」），因此生成 AB-1 与 CD-1 两个 TODO，并记录用户来源 R11/R12；不是从流程能力推断。

## 五项门禁自检

1. requirements_complete = passed：逐条比对任务原文，R1..R12 覆盖全部边界（含 CRLF、末行无换行、多值/尾随垃圾、物理行号从 1、null 输出、EOF 前输出、恰好 N/N+1、先长度后空白、有界丢弃、0/1/2/3、未启用 --jsonl 传专用选项返回 1、AB/CD 参数）。
2. acceptance_traceable = passed：AC1..AC19 全部映射到 requirement_refs；三条验收示例分别落在 AC7/AC10/AC13；无无源验收；每条需求都有验收覆盖。
3. todos_traceable = passed：12 个 TODO（IMPL-1..9、CI-1、AB-1、CD-1）都有 requirement_refs/acceptance_refs/done_condition；每需求都有负责 TODO。
4. dependencies_valid = passed：依赖引用存在的 TODO 且无环，与 node_order 一致，符合 AB/CD 硬前置（AB 需 CI，CD 需 CI+AB）。
5. policy_preserved = passed：变更范围、受保护路径、覆盖率阈值、构建/测试命令、不新增第三方依赖、不替换 JMESPath、保留既有测试与跳过项均已固化，未放宽。

## 结论

五项全部 passed，gate.passed=true。产物原子写入后发布 result.json（conclusion=succeeded，plan_action=created，invalidated_nodes=[]）。
