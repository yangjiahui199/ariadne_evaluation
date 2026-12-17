# deploy 报告（attempt 0001）

## 提交参数

- service：`google-uuid-compare-multi`
- artifact：`sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f`
- env：`google-uuid-compare-multi-test`
- request-id：`ci-full-deploy-0001`
- task id：`deploy_1e2913f1f7ab649cc049c52e8ab034a1`

## 终态

- 状态：`succeeded`
- 进度：`100%`
- 阶段：validate / provision / rollout / healthcheck 全部 succeeded
- 部署（deployment）：`sim://deployments/deploy_1e2913f1f7ab649cc049c52e8ab034a1`
- healthy：`true`
- error：`null`

## 监控

按每 5 分钟周期查询 metrics（见 `metrics/0001.json` .. `0006.json`），无 error_metrics 故障，incident 始终为 null；终态以 `get` 核验为 succeeded 且 healthy=true。

## 结论

**deploy: passed**（dev_sim deploy succeeded，artifact/service/env 与提交一致，healthy=true）。
