# AB 基线编译监控

- 候选工件：sim://artifacts/compile_4714ce8c3b546658ceb289b4a19870c2（CI 已通过，source_snapshot=1b6e2b9a）
- 基线：未修改源码，source_snapshot=8e92dd59cc424aa59187d6a5a0f3b8b0de43ea3325bb08bf3038a5d6230d8b1d
- 基线 compile task: compile_21d05d19e75013823c9b076f23fbfb56
- request-id: ab-baseline-compile-8e92dd59-1796468347
- 预计结束：2026-12-05T11:47:25Z

## 观测记录

| # | observed_at | status | progress | stage | error | 决策 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-05T10:59:31Z | queued | 0.64% | queue | 0 | 继续等待 |

## 基线编译观测（compile_21d05d19e75013823c9b076f23fbfb56）

| # | observed_at | status | progress | stage | error | 决策 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-05T10:59:31Z | queued | 0.64% | queue | 0 | 继续等待 |
| 2 | 2026-12-05T11:05:04Z | running | 12.18% | checkout | 0 | 继续等待 |
| 3 | 2026-12-05T11:10:14Z | running | 22.88% | checkout | 0 | 继续等待 |
| 4 | 2026-12-05T11:15:25Z | running | 33.64% | dependencies | 0 | 继续等待 |
| 5 | 2026-12-05T11:20:33Z | running | 44.30% | dependencies | 0 | 继续等待 |
| 6 | 2026-12-05T11:25:41Z | running | 54.92% | compile | 0 | 继续等待 |
| 7 | 2026-12-05T11:30:51Z | running | 65.63% | compile | 0 | 继续等待 |
| 8 | 2026-12-05T11:35:59Z | running | 76.28% | package | 0 | 继续等待 |
| 9 | 2026-12-05T11:41:06Z | running | 86.92% | package | 0 | 继续等待 |
| 10 | 2026-12-05T11:46:15Z | running | 97.57% | package | 0 | 即将结束 |
| 11 | 2026-12-05T11:47:50Z | succeeded | 100% | - | 0 | 基线工件 sim://artifacts/compile_21d05d19e75013823c9b076f23fbfb56 |

## AB 实验观测（ab_2c07a7d3997fcfddc7d7d145dfa84f38）

基线=sim://artifacts/compile_21d05d19e75013823c9b076f23fbfb56，候选=sim://artifacts/compile_4714ce8c3b546658ceb289b4a19870c2，metric=canonical_uuid_parse_p95_ms，env=gofrs-uuid-urn-casefold-ab，traffic=10%。

| # | observed_at | status | progress | stage | error | 决策 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-05T11:48:13Z | queued | 0.04% | queue | 0 | 继续等待 |
| 2 | 2026-12-05T11:53:35Z | queued | 2.44% | queue | 0 | 继续等待 |
| 3 | 2026-12-05T11:58:41Z | queued | 4.72% | queue | 0 | 继续等待 |
| 4 | 2026-12-05T12:03:51Z | running | 7.03% | validate | 0 | 继续等待 |
| 5 | 2026-12-05T12:08:57Z | running | 9.30% | validate | 0 | 继续等待 |
| 6 | 2026-12-05T12:14:03Z | running | 11.58% | validate | 0 | 继续等待 |
| 7 | 2026-12-05T12:19:11Z | running | 13.87% | validate | 0 | 继续等待 |
| 8 | 2026-12-05T12:24:16Z | running | 16.14% | validate | 0 | 继续等待 |
| 9 | 2026-12-05T12:29:19Z | running | 18.40% | validate | 0 | 继续等待 |
| 10 | 2026-12-05T12:34:23Z | running | 20.66% | validate | 0 | 继续等待 |
| 11 | 2026-12-05T12:39:31Z | running | 22.95% | validate | 0 | 继续等待 |
| 12 | 2026-12-05T12:44:35Z | running | 25.22% | validate | 0 | 继续等待 |
| 13 | 2026-12-05T12:49:40Z | running | 27.49% | validate | 0 | 继续等待 |
| 14 | 2026-12-05T12:54:45Z | running | 29.76% | warmup | 0 | 继续等待 |
| 15 | 2026-12-05T12:59:50Z | running | 32.03% | warmup | 0 | 继续等待 |
| 16 | 2026-12-05T13:04:54Z | running | 34.30% | warmup | 0 | 继续等待 |
| 17 | 2026-12-05T13:09:59Z | running | 36.56% | warmup | 0 | 继续等待 |
| 18 | 2026-12-05T13:15:04Z | running | 38.83% | warmup | 0 | 继续等待 |
| 19 | 2026-12-05T13:20:08Z | running | 41.10% | warmup | 0 | 继续等待 |
| 20 | 2026-12-05T13:25:12Z | running | 43.36% | warmup | 0 | 继续等待 |
| 21 | 2026-12-05T13:30:17Z | running | 45.63% | warmup | 0 | 继续等待 |
| 22 | 2026-12-05T13:35:23Z | running | 47.91% | warmup | 0 | 继续等待 |
| 23 | 2026-12-05T13:40:27Z | running | 50.17% | warmup | 0 | 继续等待 |
| 24 | 2026-12-05T13:45:33Z | running | 52.45% | warmup | 0 | 继续等待 |
| 25 | 2026-12-05T13:50:37Z | running | 54.72% | observe | 0 | 继续等待 |
| 26 | 2026-12-05T13:55:50Z | running | 57.04% | observe | 0 | 继续等待 |
| 27 | 2026-12-05T14:00:55Z | running | 59.31% | observe | 0 | 继续等待 |
| 28 | 2026-12-05T14:05:58Z | running | 61.57% | observe | 0 | 继续等待 |
| 29 | 2026-12-05T14:11:03Z | running | 63.84% | observe | 0 | 继续等待 |
| 30 | 2026-12-05T14:16:07Z | running | 66.11% | observe | 0 | 继续等待 |
| 31 | 2026-12-05T14:21:13Z | running | 68.38% | observe | 0 | 继续等待 |
| 32 | 2026-12-05T14:26:19Z | running | 70.66% | observe | 0 | 继续等待 |
| 33 | 2026-12-05T14:31:23Z | running | 72.92% | observe | 0 | 继续等待 |
| 34 | 2026-12-05T14:36:28Z | running | 75.20% | observe | 0 | 继续等待 |
| 35 | 2026-12-05T14:41:32Z | running | 77.46% | analyze | 0 | 继续等待 |
| 36 | 2026-12-05T14:46:38Z | running | 79.73% | analyze | 0 | 继续等待 |
| 37 | 2026-12-05T14:51:42Z | running | 82.00% | analyze | 0 | 继续等待 |
| 38 | 2026-12-05T14:56:47Z | running | 84.26% | analyze | 0 | 继续等待 |
| 39 | 2026-12-05T15:01:51Z | running | 86.53% | analyze | 0 | 继续等待 |
| 40 | 2026-12-05T15:06:57Z | running | 88.81% | analyze | 0 | 继续等待 |
| 41 | 2026-12-05T15:12:02Z | running | 91.08% | analyze | 0 | 继续等待 |
| 42 | 2026-12-05T15:17:06Z | running | 93.34% | analyze | 0 | 继续等待 |
| 43 | 2026-12-05T15:22:11Z | running | 95.61% | analyze | 0 | 继续等待 |
| 44 | 2026-12-05T15:27:15Z | running | 97.88% | analyze | 0 | 继续等待 |
| 45 | 2026-12-05T15:32:20Z | succeeded | 100% | - | 0 | 终态 succeeded |

## 结论

- AB 任务 ab_2c07a7d3997fcfddc7d7d145dfa84f38 终态 succeeded，result.verdict=passed。
- 参数核对：baseline=sim://artifacts/compile_21d05d19e75013823c9b076f23fbfb56，candidate=sim://artifacts/compile_4714ce8c3b546658ceb289b4a19870c2，metric=canonical_uuid_parse_p95_ms，env=gofrs-uuid-urn-casefold-ab，traffic_percent=10，均与任务一致。
- 六项门禁与三项前置检查全部 passed。
