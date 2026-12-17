# deploy 报告（attempt 0001）

- 状态：passed

## 部署参数

- service：`fatih-color-writer-count-multi`
- env：`fatih-color-writer-count-multi-test`
- artifact：`sim://artifacts/compile_88fee5c98f50e122eeacb2238d2fa687`（来自 compile 任务 `compile_88fee5c98f50e122eeacb2238d2fa687`）
- request-id：`ci-deploy-fatih-color-writer-count-multi-r2`
- task-id：`deploy_a49331a9a8eb550cf52d38d9b2f5e37d`

## 终态

- status：succeeded（`get` 核验 progress 100）
- deployment：`sim://deployments/deploy_a49331a9a8eb550cf52d38d9b2f5e37d`
- healthy：true
- 阶段：validate → provision → rollout → healthcheck，全部 succeeded。

原始证据：`create.json`、`metrics-1..6.json`、`get.json`、`logs.json`。
