---
name: dev-sim
description: Use the dev_sim CLI to create, monitor, diagnose, or cancel CI/CD tasks including compilation, deployment, functional testing, AB validation, and release. Also use it for read-only workspace snapshots or to install this skill.
---

# Dev Sim

通过 `dev_sim` 提交和跟踪 CI/CD 任务。按用户要求和已有流程选择能力及顺序，按门禁推进后续阶段。`snapshot` 用于计算本地文件的内容摘要。

## 先准备，再按需读取

1. 首次使用或 CLI 不可用时，读取 [准备与安装检查](references/setup.md)。确认 Node.js 和 CLI 版本；CLI 缺失时按该文档安装或定位已有入口。
2. 确认目标项目目录。读取 [通用任务操作](references/tasks.md)，掌握创建、状态、指标、日志和错误处理。跨目录调用时持续传入同一个 `--project-root`。
3. 按用户任务只读取需要的能力文档：

| 用户任务 | 读取 |
| --- | --- |
| 计算本地源码、测试或其他文件集合的快照 ID | [snapshot](references/snapshot.md) |
| 代码编译、构建产物 | [compile](references/compile.md) |
| 环境部署、就绪检查 | [deploy](references/deploy.md) |
| 功能测试、测试报告 | [test](references/test.md) |
| AB 对比、实验验证 | [ab](references/ab.md) |
| CD 发布、灰度或滚动发布 | [cd](references/cd.md) |
| 安装或更新项目级 skill | [skill 管理](references/skill-install.md) |

## 保持任务语义

- 对 CLI 调用使用 `--json`，先检查退出码，再检查任务 `status`。
- 保存创建返回的 `id`。恢复任务时继续查询该 ID；不因暂时没有新日志而重新创建任务。
- 在用户已授权的范围内，按任务要求和已有产物自行推进，不发起交互确认。缺少参数时先查这些来源；仍不能确定时，不猜测，报告缺失项，继续不依赖该步骤的工作。不要扩大任务范围或绕过门禁。
- 自动化首次提交每次任务尝试前，生成并保存本次的 `--request-id`。提交结果不明时，用原 key 和原参数重试；没有原 key 时先按 [通用任务操作](references/tasks.md) 核对，无法确认就报告，不重复创建。已失败任务的新尝试使用新 key。
- 对 `queued` / `running` 无严重故障时继续观察；指标明确要求停止时，按 [通用任务操作](references/tasks.md) 核验并停止原任务，只有可重试且符合已有规则才新建。对 `failed` 先查 `get` 和 `logs`，无合规重试路径就报告任务 ID、失败原因和证据。对 `canceled` 停止监控原任务。
- 任务运行配置由维护者手动管理。执行任务时，不得创建、删除或替换运行配置文件，也不得增删或修改其中任何字段。配置有问题时报告阻塞，不自行处理。
- **所有任务统一每 5 分钟检查一次**：编译、部署、功能测试、AB、CD 都适用，重试任务也不例外。提交或接手后立即单次调用 `metrics`；仍需监听时，由 Agent 每隔 5 分钟对同一 ID 重新获取状态和最新指标。不按任务类型、预计耗时或进度调整间隔。
- **由 Agent 查询、分析并决策，不用脚本轮询**。`running` 只表示任务未结束，最新指标仍可能有严重故障。每轮结合上次观测、故障证据与重试规则，动态判断是继续等下一轮，还是进入失败自愈。禁止用固定脚本、后台循环或定时命令代查，也不让脚本自动取消、重试或推进阶段。无法继续等待时，保存任务 ID、最新观测和下次检查时间；不承诺未登记的自动唤醒。
- 任务耗时较长是正常情况；不要仅为缩短等待而取消或重建任务，也不要求用户选择。推进前用 `get` 核验终态及当前门禁要求的结果。
- 不要修改持久化数据来改变任务状态或结果。
- 只依据 CLI 返回的状态、日志和报告判断结果。没有终态证据时，不把任务标记为通过。
- 将工件和报告引用当作标识原样传递；仅报告结果中有证据支持的结论。
