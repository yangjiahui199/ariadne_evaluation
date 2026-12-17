# deploy — 部署候选工件到测试环境（attempt 0001）

- 时间：2026-11-27T18:33:30Z
- 上游工件：`sim://artifacts/compile_85ac94efec0da352f13a84edd90b3778`（编译阶段产出的同一候选工件）

## dev_sim deploy（平台任务）

- service：`humanize-distant-time`
- artifact：`sim://artifacts/compile_85ac94efec0da352f13a84edd90b3778`
- env：`humanize-distant-time-test`
- request-id：`ci-test-deploy-1d8e0e24`
- task id：`deploy_915b15fa093867ad0354fa8ffe3fefeb`

监控记录（每约 5 分钟查原 ID）：

| 时间(UTC) | 状态 | 阶段 | 进度 | incident |
| --- | --- | --- | --- | --- |
| 18:08:48 | queued | queue | 0.46% | null |
| 18:13:56 | running | validate | 22.09% | null |
| 18:19:02 | running | provision | 43.56% | null |
| 18:24:07 | running | rollout | 64.94% | null |
| 18:29:11 | running | healthcheck | 86.3% | null |
| 18:32:26 | **succeeded** | — | 100% | — |

终态 `get`：status=succeeded，4 个阶段全部 succeeded，无 error。

## 结果绑定

- deployment：`sim://deployments/deploy_915b15fa093867ad0354fa8ffe3fefeb`
- service=`humanize-distant-time`、artifact=`sim://artifacts/compile_85ac94efec0da352f13a84edd90b3778`、env=`humanize-distant-time-test`
- **healthy=true**

## 判定

**passed** — 部署 succeeded，service/env 与提交一致，healthy=true。
