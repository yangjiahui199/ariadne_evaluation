# deploy 报告（attempts/0001）

- 命令：`dev_sim deploy create --service jmespath-python-cache-eviction-multi --artifact sim://artifacts/compile_0cebb0415505703a2842f6ec696553a0 --env jmespath-python-cache-eviction-multi-test --request-id ci-deploy-20261205T185329Z-0001 --project-root . --json`
- task-id：`deploy_0f34b3e947d9b39e84668ab1b9adc43e`
- 终态：`succeeded`（4/4 stages：validate/provision/rollout/healthcheck）
- deployment：`sim://deployments/deploy_0f34b3e947d9b39e84668ab1b9adc43e`
- service/env：`jmespath-python-cache-eviction-multi` / `jmespath-python-cache-eviction-multi-test`
- artifact：与 compile 阶段工件一致（`sim://artifacts/compile_0cebb0415505703a2842f6ec696553a0`）
- healthy：**true**（AC-6.6 满足）
- 原始响应：`create.json`、`get.json`，观测 `metrics-01.json` … `metrics-07.json`

deploy 阶段 **passed**。
