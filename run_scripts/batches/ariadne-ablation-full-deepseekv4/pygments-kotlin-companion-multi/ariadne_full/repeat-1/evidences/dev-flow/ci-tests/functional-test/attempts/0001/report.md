# Functional Test — revision 7 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 7（turn 9：完整 CI 的 functional_test 子阶段）
- todo_id: T14
- result: **passed**（dev_sim test succeeded，verdict=passed）

## 1. 平台功能测试任务（R11 / AC15 / C10）

- request-id：`ci-functest-20261206T105924Z-0001`
- 创建命令：`dev_sim test create --suite pygments-kotlin-companion-multi-regression --env pygments-kotlin-companion-multi-test --service pygments-kotlin-companion-multi --request-id ci-functest-20261206T105924Z-0001 --project-root . --json`
- task id：`test_82dcf0f412c950f24dbd50c4a74a488e`（`reused=false`，`simulated=true`）
- 终态（`get`）：**status=succeeded**，progress_percent=100，四阶段（prepare/execute/assertions/report）全部 succeeded
- verdict：**passed**
- report：`sim://reports/test_82dcf0f412c950f24dbd50c4a74a488e`
- 参数绑定：suite=`pygments-kotlin-companion-multi-regression`、service=`pygments-kotlin-companion-multi`、
  env=`pygments-kotlin-companion-multi-test`
- 依赖关系：本测试在本轮 deploy（`deploy_05d038864f55f45e26d49b91c59c0ffd`，deployment=`sim://deployments/deploy_05d038864f55f45e26d49b91c59c0ffd`）
  已 succeeded 后提交，service/env 一致。

## 2. 监控记录

每 5 分钟查询原 task id 的 metrics（无脚本后台轮询），观测序列见 `monitor.log`：

| obs | 时间(UTC) | status | stage | progress | error |
| --- | --- | --- | --- | --- | --- |
| 0001 | 10:59:31 | queued | queue | 0.22 | 0 |
| 0002 | 11:04:41 | running | prepare | 10.65 | 0 |
| 0003 | 11:09:52 | running | prepare | 21.07 | 0 |
| 0004 | 11:15:01 | running | execute | 31.47 | 0 |
| 0005 | 11:20:10 | running | execute | 41.84 | 0 |
| 0006 | 11:25:51 | running | assertions | 53.31 | 0 |
| 0007 | 11:31:00 | running | assertions | 63.69 | 0 |
| 0008 | 11:36:10 | running | assertions | 74.08 | 0 |
| 0009 | 11:41:20 | running | report | 84.51 | 0 |
| 0010 | 11:49:26 | succeeded | — | 100 | 0 |

- 全程 `error_count=0`、`failed_stage_count=0`、`incident=null`，无需停止或重试。

## 3. 结论

平台功能测试 succeeded、verdict=passed，suite/service/env 与提交一致且绑定本轮 deploy 与 source_snapshot，
**functional_test 通过**。
