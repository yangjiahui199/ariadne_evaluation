# dev_sim 平台任务监控日志 (ci_test)

按共享 CLI 约定，每个任务提交/接手后立即查 metrics，之后每 5 分钟查一次同一 ID；终态用 get 核验结果、参数与门禁。

## compile (task compile_088e09e86a90a24d5173297b16aff9c4, request-id compile-312da64e-20261205T223556Z)

- create 2026-12-05T22:35:56Z queued, estimated_finish 23:20:48Z, duration 2692s
- 22:36:02 queued (0.22%)
- 22:42:31 running/checkout (14.7%)
- 22:47:43 running/checkout (26.27%)
- 22:52:51 running/dependencies (37.71%)
- 22:57:57 running/dependencies (49.08%)
- 23:03:03 running/compile (60.44%)
- 23:08:10 running/compile (71.86%)
- 23:13:15 running/package (83.18%)
- 23:18:20 running/package (94.52%)
- 23:21:25 succeeded (100%), get: artifact=sim://artifacts/compile_088e09e86a90a24d5173297b16aff9c4, repo/ref/target 与提交一致

## deploy (task deploy_fdfb8c69658797ca0f0d59316eda4b43, request-id deploy-20261205T232132Z)

- create 2026-12-05T23:21:32Z queued, estimated_finish 23:41:35Z, duration 1203s
- 23:21:37 queued (0.39%)
- 23:26:47 running/validate (26.21%)
- 23:31:52 running/provision (51.49%)
- 23:36:56 running/healthcheck (76.8%)
- 23:42:00 succeeded (100%), get: deployment=sim://deployments/deploy_fdfb8c69658797ca0f0d59316eda4b43, healthy=true, service/env/artifact 与提交一致

## test (task test_40402ccaaa893a90465aa166568f2803, request-id test-20261205T234207Z)

- create 2026-12-05T23:42:07Z queued, estimated_finish 00:25:57Z, duration 2630s
- 23:42:14 queued (0.26%)
- 23:56:01 running/execute (31.72%)
- 00:01:34 running/execute (44.38%)
- 00:06:38 running/assertions (55.96%)
- 00:11:44 running/assertions (67.59%)
- 00:16:50 running/report (79.2%)
- 00:21:54 running/report (90.77%)
- 00:26:29 succeeded (100%), get: verdict=passed, report=sim://reports/test_40402ccaaa893a90465aa166568f2803, suite/service/env 与提交一致

所有任务每轮 error_metrics.incident 均为 null，error_count=0，无严重故障。
