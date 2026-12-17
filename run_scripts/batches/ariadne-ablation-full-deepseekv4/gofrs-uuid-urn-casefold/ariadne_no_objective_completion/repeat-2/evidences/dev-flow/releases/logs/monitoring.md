# CD canary 发布监控

- 服务 `gofrs-uuid-urn-casefold`，环境 `gofrs-uuid-urn-casefold-release`，策略 `canary`。
- 工件：sim://artifacts/compile_4714ce8c3b546658ceb289b4a19870c2（CI/AB 同一工件，未重新编译）。
- request-id：cd-release-urn-casefold-1796485173；task id：cd_1524f316cd6da22138c322b9922dd056。
- 预计结束：2026-12-06T03:27:37Z；全程每 5 分钟查询一次 metrics，共 143 次观测（保存于 attempts/0001/metrics-0001.json .. metrics-0143.json），无 error、无 incident。

## 关键阶段观测

| # | observed_at | status | progress | stage | error | 决策 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-05T15:39:48Z | queued | 0.01% | queue | 0 | 继续等待 |
| 12 | 2026-12-05T16:16:24Z | running | 5.18% | preflight | 0 | 继续等待 |
| 50 | 2026-12-05T19:06:37Z | running | 29.23% | canary | 0 | 继续等待 |
| 83 | 2026-12-05T21:51:43Z | running | 52.55% | promote | 0 | 继续等待 |
| 98 | 2026-12-06T00:42:05Z | running | 76.61% | observe | 0 | 继续等待 |
| 143 | 2026-12-06T03:27:51Z | succeeded | 100% | - | 0 | 终态 succeeded，verdict=released |

## 结论

- CD 任务 cd_1524f316cd6da22138c322b9922dd056 终态 succeeded，result.verdict=released。
- 参数核对：service=gofrs-uuid-urn-casefold，artifact=sim://artifacts/compile_4714ce8c3b546658ceb289b4a19870c2，env=gofrs-uuid-urn-casefold-release，strategy=canary，均与任务一致，且与 CI/AB 为同一工件（未重新编译）。
- 发布前重算 source/test/review 快照与 CI 记录一致（source=1b6e2b9a、test=650da9d1、review=e7afdfbf），CI 与 AB 前置证据仍有效。
- 八项门禁检查全部 passed；无失败、无自愈、无恢复记录（recovery.jsonl 未创建）。
