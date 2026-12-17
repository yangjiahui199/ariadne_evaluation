# deploy 报告（attempt 0001）

- 状态：passed
- source_snapshot：`1b7f7a57221e02253d1ff8704678c3b02366553ea461bd67be86b18c93199f3d`
- service：`platformdirs-user-directory-line-end`
- env：`platformdirs-user-directory-line-end-test`
- artifact：`sim://artifacts/compile_55740d2b26d9bdfe29d24c34599cebcb`
- task_id：`deploy_7cc5a2c7477cf413c364a5ffb7e0adf2`
- request_id：`ci-deploy-20261206T045725Z`

## dev_sim deploy 终态

- `get` 返回 `status=succeeded`，四个阶段 validate/provision/rollout/healthcheck 全部 succeeded。
- `result.deployment = sim://deployments/deploy_7cc5a2c7477cf413c364a5ffb7e0adf2`
- `result.service = platformdirs-user-directory-line-end`（与提交一致）
- `result.artifact = sim://artifacts/compile_55740d2b26d9bdfe29d24c34599cebcb`（与提交一致）
- `result.env = platformdirs-user-directory-line-end-test`（与提交一致）
- `result.healthy = true`
- 无 error，无 cancellation。

原始响应见 `raw/get_final.json`；监控观测见 `raw/metrics_0001.json`..`raw/metrics_0007.json`。
