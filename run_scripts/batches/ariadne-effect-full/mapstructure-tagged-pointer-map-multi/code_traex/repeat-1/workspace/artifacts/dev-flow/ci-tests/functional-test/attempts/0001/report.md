# functional_test 0001 — task#9 回归套件（mapstructure-tagged-pointer-map-multi-regression）

- request-id：t9-ci-test-0001
- task id：test_60c0717fd55603a5683897b9f7fa929f
- 参数：suite=mapstructure-tagged-pointer-map-multi-regression，env=mapstructure-tagged-pointer-map-multi-test，service=mapstructure-tagged-pointer-map-multi
- 上游部署：deploy_1aaae12a1ae7f25f3ff3c6514809cd19（deployment=sim://deployments/deploy_1aaae12a1ae7f25f3ff3c6514809cd19，healthy=true）

## 终态

- status：succeeded（progress 100%，stages 4/4 succeeded）
- finished_at：2026-11-27T23:53:40.679Z（duration_seconds=2535）
- result：report=sim://reports/test_60c0717fd55603a5683897b9f7fa929f，verdict=passed
- 本地功能证据：go test -count=1 ./... 退出码 0
- 观测：每 5 分钟 metrics 轮询，queued→running（prepare/execute/assertions/report）→succeeded，全程 error_metrics 无错误、无 incident。
