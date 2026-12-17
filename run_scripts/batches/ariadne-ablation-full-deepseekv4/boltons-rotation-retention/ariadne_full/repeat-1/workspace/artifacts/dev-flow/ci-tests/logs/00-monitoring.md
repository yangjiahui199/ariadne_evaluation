# CI 平台任务监控日志

三个平台任务均提交后立即单次查询 `metrics`，此后每 5 分钟轮询原任务 ID，终态用 `get` 核验。全部进入 `succeeded` 终态，无错误、无需停止的 incident、无重试。

## compile — compile_2255cc0560af5f4820a193a038ad807f

- request-id: ci-compile-20261204T083625Z
- 参数: repo=mahmoud/boltons, ref=43bc20eb4f7facac26f3fb9dd249932e03cfe7239bcc9cfd64d3be373451592a, target=default
- 08:36:37Z metrics: queued, 0.56%, queue
- 08:41:46Z metrics: running, 15.11%, checkout
- 08:46:54Z metrics: running, 29.67%, dependencies (1/4)
- 08:51:59Z metrics: running, 44.05%, dependencies (1/4)
- 08:57:04Z metrics: running, 58.42%, compile (2/4)
- 09:02:08Z metrics: running, 72.74%, compile (2/4)
- 09:07:21Z metrics: running, 87.5%, package (3/4)
- 09:11:45Z get: succeeded, 100%
- artifact: sim://artifacts/compile_2255cc0560af5f4820a193a038ad807f

## deploy — deploy_7cea237a489bd010a1b863c09f7d91db

- request-id: ci-deploy-20261204T091236Z
- 参数: service=boltons-rotation-retention, artifact=sim://artifacts/compile_2255cc0560af5f4820a193a038ad807f, env=boltons-rotation-retention-test
- 09:12:40Z metrics: queued, 0.17%, queue
- 09:17:46Z metrics: running, 13.43%, validate
- 09:22:52Z metrics: running, 26.69%, validate
- 09:27:57Z metrics: running, 39.95%, provision (1/4)
- 09:33:01Z metrics: running, 53.13%, rollout (2/4)
- 09:38:05Z metrics: running, 66.32%, rollout (2/4)
- 09:43:10Z metrics: running, 79.53%, healthcheck (3/4)
- 09:48:14Z get: running, 92.74%, healthcheck
- 09:51:01Z get: succeeded, 100%
- deployment: sim://deployments/deploy_7cea237a489bd010a1b863c09f7d91db, healthy=true

## functional_test — test_e70879a599ace672c9e6f8d68f1772ee

- request-id: ci-test-20261204T095149Z
- 参数: suite=boltons-rotation-retention-regression, env=boltons-rotation-retention-test, service=boltons-rotation-retention
- 09:51:55Z metrics: queued, 0.25%, queue
- 09:57:02Z metrics: running, 13.09%, prepare
- 10:02:06Z metrics: running, 25.83%, prepare
- 10:07:18Z metrics: running, 38.91%, execute (1/4)
- 10:12:23Z metrics: running, 51.7%, execute (1/4)
- 10:17:29Z metrics: running, 64.53%, assertions (2/4)
- 10:22:34Z metrics: running, 77.3%, report (3/4)
- 10:27:41Z get: running, 90.08%, report
- 10:31:36Z get: succeeded, 100%
- report: sim://reports/test_e70879a599ace672c9e6f8d68f1772ee, verdict=passed
