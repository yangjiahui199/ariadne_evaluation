# deploy attempt 0001 (turn 9 最终交付)

- generated_at: 2026-11-27T22:47:11Z
- request_id: `ci-turn9-deploy-0001`
- task_id: `deploy_416e000811c2d03cd081c23ec3ed0737`

## 结论：succeeded（healthy=true）

### 参数

- service: `jp-multi-cli`
- artifact: `sim://artifacts/compile_22238e63defefe9ca4723c05553aa09c`（本轮 compile 产出的候选工件）
- env: `jp-multi-test`

### 结果

- 终态：`succeeded`（4/4 阶段 validate → provision → rollout → healthcheck 全部 succeeded）
- deployment: `sim://deployments/deploy_416e000811c2d03cd081c23ec3ed0737`
- healthy: `true`
- duration_seconds: 1654（符合 ci.deploy ≥1200s 的最短时长要求）
- finished_at: `2026-11-27T23:14:45.101Z`，`get` 核验 result.deployment/service/artifact/env 与提交一致、healthy=true。

该部署作为本轮 functional_test 的对应部署。
