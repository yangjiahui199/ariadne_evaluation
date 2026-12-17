# CI 监控日志

## 2026-12-05T10:11:17Z — compile create

- request_id=`ci-compile-20261205T101117Z`
- task_id=`compile_24b45f7af817df265766473c79ac9d80`
- repo=`python-humanize/humanize` ref=`170131d3…` target=`default`
- status=queued, duration_seconds=1859, estimated_finish_at=2026-12-05T10:42:16Z

## 2026-12-05T10:11:22Z — compile metrics #1

- status=queued, progress=0.25%, stages 0/4, error_count=0, incident=null
- 判断：健康排队中，无需停止。next_check_at=10:16:22Z

## compile 终态（2026-12-05T10:42:16Z）

- succeeded，artifact=`sim://artifacts/compile_24b45f7af817df265766473c79ac9d80`，repo=python-humanize/humanize，ref=170131d3…，target=default。

## deploy（2026-12-05T10:43:37Z → 11:11:04Z）

- request_id=`ci-deploy-20261205T104337Z`，task_id=`deploy_7de0aff718ac93f0d00a5a529e14387c`
- 每 5 分钟 metrics 观察：validate→provision→rollout→healthcheck 全程无 error_metrics 异常
- 终态 succeeded，healthy=true，deployment=`sim://deployments/deploy_7de0aff718ac93f0d00a5a529e14387c`

## functional_test（2026-12-05T11:12:12Z → 11:55:21Z）

- request_id=`ci-test-20261205T111212Z`，task_id=`test_7efe1d931c6e65767ffcfd3d7843820e`
- 每 5 分钟 metrics 观察：prepare→execute→assertions→report 全程无 error_metrics 异常
- 终态 succeeded，verdict=passed，suite=humanize-distant-time-regression，env=humanize-distant-time-test，service=humanize-distant-time

## 门禁与产物（2026-12-05T11:58:00Z）

- 五阶段 + artifact_alignment 全部 passed；result.json 通过 output.schema.json 校验（jsonschema VALID）。
