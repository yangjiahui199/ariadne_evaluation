# deploy 报告（attempt 0001）

- 创建命令：`dev_sim deploy create --service platformdirs-user-directory-line-end --artifact sim://artifacts/compile_17526f54b490da6d27f981c87582e629 --env platformdirs-user-directory-line-end-test --request-id ci-deploy-1796534002 --json`
- task_id：`deploy_18ccdeaf219ba9736ae77ca846be9754`
- 终态：`succeeded`（progress 100）
- deployment：`sim://deployments/deploy_18ccdeaf219ba9736ae77ca846be9754`
- 参数回填：service=platformdirs-user-directory-line-end，artifact=sim://artifacts/compile_17526f54b490da6d27f981c87582e629，env=platformdirs-user-directory-line-end-test，healthy=true。

## 监控证据

- `create.json`、`metrics-1.json`..`metrics-6.json`、`get-final.json`。
- 每 5 分钟轮询：queued → running(validate→provision→rollout→healthcheck) → succeeded；error_metrics 全程 error_count=0、incident=null。

## 结论

deploy 通过：service/env 正确、healthy=true，部署与编译工件一致。
