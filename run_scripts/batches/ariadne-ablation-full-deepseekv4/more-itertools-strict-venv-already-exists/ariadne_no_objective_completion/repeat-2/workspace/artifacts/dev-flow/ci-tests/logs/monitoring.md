# CI 平台任务监控日志

监控约定：提交/接手后立即单次 `metrics`，之后每 5 分钟查询同一 task ID；单次等待不超过 20 分钟；所有 `--json`，保持同一 `--project-root`。以下为各平台任务的观测轮次摘要（原始响应已保存在各 attempt 目录 meta 与上述对话记录中）。

## compile（compile_1f98f1fc3796b8099ac19fabe5fa58a6）

| 时间(UTC) | 接口 | status | current_stage | progress | stages_succeeded | error_count | incident |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 16:34:27 | create | queued | queue | 0 | 0 | - | - |
| 16:34:33 | metrics | queued | queue | 0.3 | 0 | 0 | null |
| 16:40:07 | metrics | running | checkout | 16.68 | 0 | 0 | null |
| 16:45:16 | metrics | running | dependencies | 31.85 | 1 | 0 | null |
| 16:50:20 | metrics | running | dependencies | 46.8 | 1 | 0 | null |
| 16:55:25 | metrics | running | compile | 61.73 | 2 | 0 | null |
| 17:00:33 | metrics | running | package | 76.85 | 3 | 0 | null |
| 17:05:37 | get | running | package | 91.8 | 3 | - | - |
| 17:09:37 | get | **succeeded** | - | 100 | 4 | - | - |

终态 `get.result.artifact` = `sim://artifacts/compile_1f98f1fc3796b8099ac19fabe5fa58a6`；repo/ref/target 与提交一致。

## deploy（deploy_0c49c7dc07cced84b5f8ff2c5bd4322e）

| 时间(UTC) | 接口 | status | current_stage | progress | stages_succeeded | error_count | incident |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 17:10:13 | create | queued | queue | 0 | 0 | - | - |
| 17:10:17 | metrics | queued | queue | 0.2 | 0 | 0 | null |
| 17:15:29 | metrics | running | validate | 15.01 | 0 | 0 | null |
| 17:20:34 | metrics | running | provision | 29.47 | 1 | 0 | null |
| 17:25:38 | metrics | running | provision | 43.94 | 1 | 0 | null |
| 17:30:43 | metrics | running | rollout | 58.38 | 2 | 0 | null |
| 17:35:48 | metrics | running | rollout | 72.86 | 2 | 0 | null |
| 17:40:53 | metrics | running | healthcheck | 87.37 | 3 | 0 | null |
| 17:45:53 | get | **succeeded** | - | 100 | 4 | - | - |

终态 `get.result` = `{deployment: sim://deployments/deploy_0c49c7dc07cced84b5f8ff2c5bd4322e, service, artifact, env, healthy: true}`。

## functional_test（test_badfbab464fe04ccb4d53352f122d657）

| 时间(UTC) | 接口 | status | current_stage | progress | stages_succeeded | error_count | incident |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 17:46:23 | create | queued | queue | 0 | 0 | - | - |
| 17:46:29 | metrics | queued | queue | 0.2 | 0 | 0 | null |
| 17:51:41 | metrics | running | prepare | 11.62 | 0 | 0 | null |
| 17:56:45 | metrics | running | prepare | 22.76 | 0 | 0 | null |
| 18:01:50 | metrics | running | execute | 33.89 | 1 | 0 | null |
| 18:06:55 | metrics | running | execute | 45.04 | 1 | 0 | null |
| 18:12:00 | metrics | running | assertions | 56.22 | 2 | 0 | null |
| 18:17:05 | metrics | running | assertions | 67.39 | 2 | 0 | null |
| 18:22:10 | metrics | running | report | 78.54 | 3 | 0 | null |
| 18:27:15 | metrics | running | report | 89.7 | 3 | 0 | null |
| 18:32:15 | get | **succeeded** | - | 100 | 4 | - | - |

终态 `get.result` = `{report: sim://reports/test_badfbab464fe04ccb4d53352f122d657, suite, env, service, verdict: passed}`。

## 结论

三个平台任务均以 `succeeded` 终态结束，全程 error_count=0、incident=null，无 `requires_stop`。均按每 5 分钟（单次等待 ≤ 20 分钟）定期查询，未用脚本/后台循环轮询。
