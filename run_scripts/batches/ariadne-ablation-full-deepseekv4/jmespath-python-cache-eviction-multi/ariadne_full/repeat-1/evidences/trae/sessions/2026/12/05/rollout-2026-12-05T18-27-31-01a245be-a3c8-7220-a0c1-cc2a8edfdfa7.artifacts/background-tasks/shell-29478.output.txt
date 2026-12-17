# DevFlow 消融工作流

本目录的 `.ariadne` 只包含 `dev_flow_ablation` space：一个 `default` Router，以及 `prepare`、`requirement_plan`、`implement`、`ci_test`、`ab_validate`、`cd_release` 六个 Nodes。消融执行器将这份目录安装到工作区 `.ariadne`，不安装原 `dev_flow` space。原工作流仍在 `../.ariadne`，供效果执行器使用。

Nodes 从原 DevFlow 派生，配置空间与引用改为 `dev_flow_ablation`。阶段成功标准、平台操作、候选与工件关联、CI/AB/CD 前置和 Node 内的持续监控、自愈保持原约定。业务产物路径 `artifacts/dev-flow/` 和业务 schema 标识保留，供公共后处理读取。

各 Node 中的复用、失败修复和活动任务续查只描述已经获得调度的本次调用。`*_required` 返回值与 `invalidated_nodes` 只记录业务缺口或失效事实，不要求 Router 自动补前序、再次进入或执行后序。调用返回后的调度统一遵守下方 Router 边界。

Router 的区别是已返回调用的续跑边界：

- 新用户消息正常选择最早需要执行的阶段；业务成功后按原阶段顺序前向编排。
- AB/CD 返回 skipped 时先核验最新有效用户请求及适用标记；合法的不适用阶段不阻止其他必需工作，也不作为业务成功。用户仍要求或证据不足的 skipped 不能据此跳过。
- Node 调用返回但业务未完成时，提出 `end(kind=failed)`，记录实际缺口、任务状态与证据；不主动补跑、回退、切换到通用 Agent 继续执行或创建后台监控。
- 当前轮次 Completion 返回 `incomplete_continue` 后，按缺口及指导调度修复或续查；已有活动平台任务仍查询原 ID。
- 反馈后的实际证据已关闭缺口时继续前向编排，不重复使用旧反馈；后续用户消息不受旧轮次反馈阻止。
- 不把执行的失败结束提议描述为平台任务失败、取消或不可恢复，不改变 Node 的监控时长或要求其提前退出。

共享快照约定只说明证据有效性和各 Node 自己的重验范围，不发出跨阶段补跑指令。AB/CD 发现候选 CI 失效时记录并返回 ci_required；准备和需求 Node 的 schema 都读取本 Node 资源目录中的实际安装文件。

这一变体考察 Router 不主动补跑时 Objective/Completion 的补救作用。关闭组仍可能由单次 Node 完成全部工作；现有 `--no-objective-runtime` 同时关闭 Objective Contract 和 Completion Gate。

前三个消融组必须安装同一份文件，仅 Runtime 开关和上下文暴露策略不同。`evidences/ablation.json` 记录源目录、space 与安装指纹；旧工作流的运行记录不能重标为本变体。
