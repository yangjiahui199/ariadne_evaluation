# CD 发布监控日志（boltons-rotation-retention）

- Node：dev_flow_ablation/cd_release
- 候选 CI：`artifacts/dev-flow/ci-tests/ci.json`（succeeded，artifact=sim://artifacts/compile_2255cc0560af5f4820a193a038ad807f）
- 候选 AB：`artifacts/dev-flow/experiments/ab.json`（succeeded，verdict=passed，同一候选工件）
- 目标：service=boltons-rotation-retention，env=boltons-rotation-retention-release，strategy=canary
- 历史发布：`artifacts/dev-flow/releases/` 无匹配记录 → 新建发布（不复用）
- 源码快照（复算核验）：`43bc20eb4f7facac26f3fb9dd249932e03cfe7239bcc9cfd64d3be373451592a` 与 CI/AB 一致

## 发布任务（dev_sim cd）

- request_id：`cd-release-20261204T145151Z`
- task_id：`cd_a225de754cb34fe5876b9bcf84367405`
- 创建时间：2026-12-04T14:52:05.080Z；预计结束：2026-12-05T03:54:50.080Z（46965s）

### 观测
| 时间(UTC) | 状态 | 进度% | 错误 | 判断 |
| --- | --- | --- | --- | --- |
| 14:53:11 | queued | 0.14 | 0 / incident=null | 正常排队，继续观察 |
| 15:31:15 | running | 5.00 | 0 / incident=null | 进入 preflight 阶段 |
| 18:39:41 | running | 29.07 | 0 / incident=null | 进入 canary 阶段（preflight succeeded） |
| 21:47:47 | running | 53.10 | 0 / incident=null | 进入 promote 阶段（canary succeeded） |
| 00:50:40 | running | 76.47 | 0 / incident=null | 进入 observe 阶段（promote succeeded） |
| 03:54:50 | succeeded | 100 | 0 | 发布成功终态；get.result.verdict=released |

### 结论
- CLI `get`：status=succeeded，result.verdict=released。
- report：sim://releases/cd_a225de754cb34fe5876b9bcf84367405。
- 四阶段 preflight/canary/promote/observe 全部 succeeded；全流程无错误/incident，无自愈动作。
- 参数核验：service=boltons-rotation-retention，artifact=sim://artifacts/compile_2255cc0560af5f4820a193a038ad807f（与 CI/AB 同一工件），env=boltons-rotation-retention-release，strategy=canary。
