# deploy 报告（attempt 0001）

## dev_sim 部署（平台任务）

- request-id：`mapstructure-ci-deploy-0001`
- task ID：`deploy_8635ed4b5200af5c66544ac2bad0060b`
- 参数：`service=mapstructure-tagged-pointer-map-multi`、`artifact=sim://artifacts/compile_bb1073cbd0294e301fb899037406207b`、`env=mapstructure-tagged-pointer-map-multi-test`
- 终态：`succeeded`（get 核验，四阶段 validate/provision/rollout/healthcheck 全部 succeeded）
- deployment：`sim://deployments/deploy_8635ed4b5200af5c66544ac2bad0060b`
- `healthy=true`

## 结论

候选工件已部署到测试环境 `mapstructure-tagged-pointer-map-multi-test`，service/env/artifact 与提交一致，
`succeeded` 且 `healthy=true`。**deploy 通过。**
