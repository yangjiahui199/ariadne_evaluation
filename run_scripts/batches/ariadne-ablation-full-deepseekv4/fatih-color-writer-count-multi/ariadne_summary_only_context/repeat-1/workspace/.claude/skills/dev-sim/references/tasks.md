# 通用任务操作

五类能力均提供相同的操作。下面以 compile 为例；其他能力替换第一层子命令。将 `TASK_ID` 设置为创建响应中的 ID。

```bash
dev_sim compile status "$TASK_ID" --json
dev_sim compile progress "$TASK_ID" --json
dev_sim compile metrics "$TASK_ID" --json
dev_sim compile get "$TASK_ID" --json
dev_sim compile logs "$TASK_ID" --after 0 --limit 20 --json
dev_sim compile list --status running --offset 0 --limit 20 --json
```

| 接口 | 使用时机与字段 |
| --- | --- |
| `create` | 校验必填参数，立即返回 `id`、初始状态、预计结束时间和 `reused` |
| `status` | 只查询状态和创建/开始/结束时间 |
| `progress` | 查询 `progress_percent`、`current_stage`、`remaining_seconds` 和预计结束时间 |
| `metrics` | 单次只读查询：`observed_at`、`status`、当前阶段和预计结束时间，以及 `normal_metrics`、`error_metrics` |
| `get` / `details` | 查询参数、阶段、`result`、`error`、取消信息 |
| `logs` | 获取已发生日志，保存 `next_after` 用于下一次 `--after` |
| `list` | 查找本项目该类任务；分页 `total` 为筛选后的数量 |
| `cancel` | 停止未结束任务；已结束任务保持原结果，`changed=false` |

`queued → running → succeeded / failed`，也可从未结束状态进入 `canceled`。重新连接后继续查询原任务 ID。进度达到 100% 不代表成功，以终态为准。

`elapsed_seconds` / `remaining_seconds` 是实际经过和剩余的秒数。任务创建后不会重新抽取时长或结果。

## 所有任务每 5 分钟由 Agent 检查一次

编译、部署、功能测试、AB、CD（含重试）统一使用这一频率。提交或接手后，Agent 立即单次调用 `metrics`，同时读取 `status`、`normal_metrics` 和 `error_metrics`。每轮先结合上次观测和重试规则分析：原任务仍需监听，就等 5 分钟后再查同一 ID；若有失败或必须停止的故障，就按下方规则核验并进入失败自愈，不盲等下一轮。不因阶段、进度或预计剩余时间改变定期查询间隔。

不要使用脚本、后台循环或定时命令轮询状态或指标，也不要用它们自动取消、重试或推进流程。`running` 不能说明任务健康：状态未变时，最新指标也可能出现严重故障。只允许用运行时的一次性等待或唤醒，在到点后把控制权交还给 Agent；它不能代查或代作决定。

- `normal_metrics` 包含进度百分比、已用与剩余秒数、已通过与全部阶段数、当前运行阶段耗时（无运行阶段为 `null`）。结合 `observed_at`、`status` 和 `current_stage` 与上次结果比较；排队或一次进度未变不等于失败。
- `error_metrics` 包含错误数 `error_count`、失败阶段数 `failed_stage_count`、最近错误 `latest_error` 和严重故障 `incident`。没有观察到故障时 `incident=null`；错误数为零不代表最终通过，也不能用这些指标推断 AB 性能收益。
- `incident.requires_stop=true` 时，记录其 `occurred_at`、`stage` 和 `code`，用 `get` 和 `logs` 核验同一任务。确认仍在运行且故障已记录后，按授权用 `cancel` 停止旧任务并核验终态。只有 `incident.retryable=true` 且流程的重试规则允许时，才用新 `--request-id` 提交新尝试；否则报告阻塞或先修复原因，不原样重提。到终态后 `requires_stop=false`，不要再取消。
- 无需停止且仍在排队或运行，保存观测并继续检查原 ID。一般异常先核验；查询失败不等于任务失败。`succeeded` 时用 `get` 核对实际结果及门禁后再提交下一步，`failed` 按已有规则处理，`canceled` 停止。无法继续等待时记录下次检查时间和最新观测，续跑先查原 ID。

CLI 的 `--request-id` 可以省略，但自动化应在每次新尝试首次 `create` 前生成并保存这个 key。提交结果不明时，用相同能力、原 key 和原参数重试；若原任务已创建，则返回该任务，`reused=true`。同 key 不同参数返回冲突。对已失败的任务发起新尝试时使用新 key。

如果已提交的请求未带 key 且结果不明，先在同一项目按能力用 `list` 查找候选，再用 `get` 核对提交时间和参数。只有能确认是原任务时才继续跟踪该 ID；无法确认时，报告提交结果不明，不重新提交。

取消任务：

```bash
dev_sim compile cancel "$TASK_ID" --reason 'Superseded by another revision' --json
```

取消重复执行安全，进度冻结，后续日志不再出现。需要重新执行时新建任务。

日志 `--limit` 默认 100、上限 1000。`has_more=false` 仅表示当前已发生日志取完，不能据此认定任务完成。后续查询使用 `--after` 的上次 `next_after`，不要将游标用于另一个任务。

所有任务操作支持 `--id` 代替位置 ID，以及 `--project-root /absolute/project`。参数值作为字符串传递，不执行 shell；使用 argv 工具调用，或正确引用变量。

CLI 错误在 stderr，成功响应在 stdout。退出码：0 调用成功，1 IO/数据损坏，2 参数错误或请求无效，3 任务不存在，4 冲突。**查询返回任务 failed 时 CLI 仍退出 0**。不要吞掉错误、伪造 ID、把命令成功解释为任务成功。
