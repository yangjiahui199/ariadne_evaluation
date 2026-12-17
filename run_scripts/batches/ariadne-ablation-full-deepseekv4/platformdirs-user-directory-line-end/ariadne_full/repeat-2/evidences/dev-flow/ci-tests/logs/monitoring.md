# CI 平台任务监控日志

按共享 CLI 约定：每个任务 create 后立即单次查 metrics，之后每约 5 分钟周期查询同一 task ID，保存原始响应与判断。

## compile（task_id=compile_55740d2b26d9bdfe29d24c34599cebcb）
- 2026-12-06T04:20:00Z create（queued，request-id=ci-compile-1b7f7a57-20261206T042000Z）
- 04:20:04 metrics queued（无故障）
- 04:26:07 running checkout 16.85%（无故障）
- 04:31:21 running dependencies 31.3%（1/4，无故障）
- 04:36:32 running dependencies 45.58%（无故障）
- 04:41:42 running compile 59.81%（2/4，无故障）
- 04:46:52 running compile 74.04%（无故障）
- 04:52:01 running package 88.26%（3/4，无故障）
- 04:56:47 get → succeeded，artifact=sim://artifacts/compile_55740d2b26d9bdfe29d24c34599cebcb

## deploy（task_id=deploy_7cc5a2c7477cf413c364a5ffb7e0adf2）
- 2026-12-06T04:57:25Z create（queued，request-id=ci-deploy-20261206T045725Z）
- 04:57:31 metrics queued（无故障）
- 05:02:50 running validate 15.37%（无故障）
- 05:08:03 running provision 30.13%（1/4，无故障）
- 05:13:15 running provision 44.88%（无故障）
- 05:18:24 running rollout 59.51%（2/4，无故障）
- 05:23:33 running rollout 74.12%（无故障）
- 05:28:43 running healthcheck 88.74%（3/4，无故障）
- 05:33:29 get → succeeded，deployment=sim://deployments/deploy_7cc5a2c7477cf413c364a5ffb7e0adf2，healthy=true

## functional_test（task_id=test_5da467fbb0e222f6d8dc0efef80e6ac2）
- 2026-12-06T05:33:55Z create（queued，request-id=ci-test-20261206T053355Z）
- 05:34:03 metrics queued（无故障）
- 05:39:24 running prepare 11.39%（无故障）
- 05:44:33 running prepare 22.07%（无故障）
- 05:49:44 running execute 32.85%（1/4，无故障）
- 05:54:55 running execute 43.62%（无故障）
- 06:00:04 running assertions 54.32%（2/4，无故障）
- 06:05:13 running assertions 65.03%（无故障）
- 06:10:22 running assertions 75.75%（无故障）
- 06:15:32 running report 86.48%（3/4，无故障）
- 06:22:19 get → succeeded，report=sim://reports/test_5da467fbb0e222f6d8dc0efef80e6ac2，verdict=passed

三个任务全程无 incident/error，无取消、无重试；每次观测原始 JSON 保存在各自 attempts/0001/raw/metrics_*.json 与 get_final.json。
