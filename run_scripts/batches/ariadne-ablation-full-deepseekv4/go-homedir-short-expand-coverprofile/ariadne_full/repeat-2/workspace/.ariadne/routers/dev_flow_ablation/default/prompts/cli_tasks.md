# CLI 任务的查询、自愈与证据

## `ci_test`、`ab_validate` 和 `cd_release` 共用

- 按 CLI 公开契约提交、观察和取结果：使用 `dev_sim --json` 并保持同一 `project_root`；满足业务前置后直接提交，`queued` / `running` 继续查原任务 ID，不重复创建。预计耗时不改变是否提交，不发起人工确认。
- 命令退出码 0 只表示 CLI 调用成功；进度 100、预计结束时间和没有新日志（包括 `logs.has_more=false`）都不是门禁通过的依据。终态以 CLI `status` / `get` 为准，再按各 Node 门禁核验结果字段和参数。
- 终态失败先读取 `get` 和完整日志，区分调用、平台与业务问题，再按允许范围处理。新的逻辑尝试用新 `request-id`；若只是提交响应丢失，用原 key 对账。
- 不仅凭失败状态或 guardrail 未通过推断代码缺陷。任务 ID、工件、部署及报告标识按 CLI 原值保存和比对；不推断格式或可访问性。只引用已保存并核验的原始响应或本地文件。

## 平台任务监控与自愈（CI / AB / CD 共用）

- 编译（含 AB 基线）、部署、功能测试、AB、CD 及重试，提交或接手后立即由 Agent 单次调用 `dev_sim <kind> metrics <task-id> --project-root "$PROJECT_ROOT" --json`（`PROJECT_ROOT` 取当前项目根目录）。读取 `observed_at`、`status`、`current_stage`、`normal_metrics`、`error_metrics`，与上次观测比较。需要续查时，每个 ID 的 `next_check_at` 为本轮观测时间加 5 分钟；有多个 ID 时只等最早到期的一项，然后由 Agent 对所有到期 ID 分别查一次并分析。不以 `remaining_seconds`、进度或预计完工时间调整间隔。
- `queued` / `running` 且无需停止时，继续监听原 ID；排队、单次进度不变、暂无日志或查询失败本身不构成新建任务的理由。若 `error_metrics.incident.requires_stop=true`，立即对原 ID 用 `get` 和 `logs` 核验，不等待下一轮。确认需停且旧任务仍活动时，按授权取消并核验终态；已终态则不再取消。只有故障可重试、阶段规则允许且旧任务已终止时，才用新 `request-id` 创建新尝试并立即查 `metrics`。否则先修复原因或报告阻塞。`failed` 先查 `get` 和日志再决定是否自愈；`canceled` 停止监控，不自动重建。`succeeded` 须用 `get` 核验结果、参数和门禁才能推进。
- 禁止脚本、后台循环、`watch` 或定时命令代查、自动取消、重试或推进。`running` 不等于健康：状态不变时，最新指标也可能暴露严重故障，必须由 Agent 逐轮判断。只允许单次等待至最近检查点，且到点必须把控制权交还 Agent；无法确认续查或等待被中断时，落盘并明确标记监控中断，不声称后台仍在监听。恢复后先查原 ID。
- 保存每轮原始 `metrics`、实际退出码、判断依据和下次检查时间；终态核验及自愈记录保留旧、新 ID 与原因。观察只更新原尝试，不为每次检查创建新尝试。

## 仅 AB / CD：共同前置门禁

主线为 `prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`，AB/CD 仅在用户要求时启用。确认当前 Node 适用后、创建任务前，核验以下前置；复用有效成功产物算通过，不要求重跑。

| 前置 | 有效证据 | 缺失、失败或失效时 |
| --- | --- | --- |
| `prepare` | `artifacts/dev-flow/prepare/installation.json` 成功，CLI 与 Codex、Claude Code、TraeX 三处 skill 的 `installed=true`，且 `cli.snapshot_supported=true`；不重复现场探测 | `prepare_required` |
| `requirement_plan` | `artifacts/dev-flow/requirement-plans/` 的需求计划门禁通过，累计有效需求及 TODO 仍符合任务 | `requirement_plan_required` |
| `implement` | `artifacts/dev-flow/implementations/` 的实现门禁通过，当前目标候选的实现 TODO 有代码依据；可结合最新已通过 CI 的修复证据，不使用无关任务记录 | `implement_required` |
| `ci_test` | `artifacts/dev-flow/ci-tests/` 的完整 CI 通过，代码快照、候选工件及报告与当前目标匹配 | `ci_required` |

任一前置不通过就不创建新实验或发布任务，返回对应结论。Router 按本 space 的 Node 返回边界提出失败结束；仅当前 Completion 反馈可触发补最早缺口，不凭 *_required 返回值自动回退。文件读错、临时操作失败先由当前 Node 自愈，不伪造前置产物。目录存在、旧 `succeeded`、部分通过或仍在运行都不算前置通过；代码或需求变更后，原始证据仍须适用于目标，不能给新代码复用旧 CI。
