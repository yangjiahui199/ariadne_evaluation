# deploy 报告（attempt 0001）

## 结论：succeeded，healthy=true

- task_id：`deploy_7de0aff718ac93f0d00a5a529e14387c`
- request_id：`ci-deploy-20261205T104337Z`
- service：`humanize-distant-time`
- artifact：`sim://artifacts/compile_24b45f7af817df265766473c79ac9d80`（= 本轮 compile 成功工件）
- env：`humanize-distant-time-test`
- deployment：`sim://deployments/deploy_7de0aff718ac93f0d00a5a529e14387c`
- result.healthy：`true`

四阶段全部 succeeded（validate → provision → rollout → healthcheck），`error=null`。原始响应见 `create.json`、`get.json`。
