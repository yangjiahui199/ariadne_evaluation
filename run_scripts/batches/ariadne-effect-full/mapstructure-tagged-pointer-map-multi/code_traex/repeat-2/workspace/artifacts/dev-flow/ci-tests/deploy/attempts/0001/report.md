# Deploy — attempt 0001

- plan_id: rp-mapstructure-tagged-pointer-map
- source_snapshot: b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39

## dev_sim 模拟部署

- request-id: ci-deploy-b60fbd5f-20261127T231639Z
- task_id: deploy_1e4ab8b5868a2449d1863cb5584d3f05
- 参数：service=mapstructure-tagged-pointer-map-multi, artifact=sim://artifacts/compile_7da9a746c451ba45742d5961c1f27e32, env=mapstructure-tagged-pointer-map-multi-test
- 终态：succeeded（4/4 阶段 succeeded：validate/provision/rollout/healthcheck）
- result.deployment: `sim://deployments/deploy_1e4ab8b5868a2449d1863cb5584d3f05`
- result.healthy: true
- service/artifact/env 与提交一致。

## 观测时间线（摘要）

提交 23:16:39Z → queued → running（validate→provision→rollout→healthcheck）→ succeeded 23:45:01Z，期间每 5 分钟查询 metrics，无 error/incident。
