# Deploy — revision 7 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 7（turn 9：完整 CI 的 deploy 子阶段）
- todo_id: T13
- result: **passed**（dev_sim deploy succeeded，healthy=true）

## 1. 平台部署任务（R11 / AC15 / C10）

- request-id：`ci-deploy-20261206T101918Z-0001`
- 创建命令：`dev_sim deploy create --service pygments-kotlin-companion-multi --artifact sim://artifacts/compile_b2e03230bb9bbfc772320a64686771ad --env pygments-kotlin-companion-multi-test --request-id ci-deploy-20261206T101918Z-0001 --project-root . --json`
- task id：`deploy_05d038864f55f45e26d49b91c59c0ffd`（`reused=false`，`simulated=true`）
- 终态（`get`）：**status=succeeded**，progress_percent=100，四阶段（validate/provision/rollout/healthcheck）全部 succeeded
- deployment：`sim://deployments/deploy_05d038864f55f45e26d49b91c59c0ffd`
- 参数绑定：service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-test`、
  artifact=`sim://artifacts/compile_b2e03230bb9bbfc772320a64686771ad`（= compile 阶段成功 artifact）
- healthy：**true**

## 2. 监控记录

每 5 分钟查询原 task id 的 metrics（无脚本后台轮询），观测序列见 `monitor.log`：

| obs | 时间(UTC) | status | stage | progress | error |
| --- | --- | --- | --- | --- | --- |
| 0001 | 10:19:26 | queued | queue | 0.32 | 0 |
| 0002 | 10:24:36 | running | validate | 13.52 | 0 |
| 0003 | 10:29:46 | running | validate | 26.7 | 0 |
| 0004 | 10:34:56 | running | provision | 39.89 | 0 |
| 0005 | 10:40:08 | running | rollout | 53.16 | 0 |
| 0006 | 10:45:20 | running | rollout | 66.42 | 0 |
| 0007 | 10:50:28 | running | healthcheck | 79.55 | 0 |
| 0008 | 10:55:38 | running | healthcheck | 92.75 | 0 |
| 0009 | 10:58:56 | succeeded | — | 100 | 0 |

- 全程 `error_count=0`、`failed_stage_count=0`、`incident=null`，无需停止或重试。

## 3. 结论

平台部署 succeeded、healthy=true，service/env/artifact 与提交一致且绑定当前 source_snapshot，**deploy 通过**。
