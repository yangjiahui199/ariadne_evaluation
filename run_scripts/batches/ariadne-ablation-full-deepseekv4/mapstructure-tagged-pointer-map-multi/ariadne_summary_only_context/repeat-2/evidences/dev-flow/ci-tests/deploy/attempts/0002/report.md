# deploy 报告（attempt 0002）

- 阶段: deploy
- 状态: passed
- source_snapshot: `e6c55ab138b1a2d7dba8770f2d206e28a99baf3b0d908e09a3c1a4f20eaed3ec`

## 部署参数

- 命令：`dev_sim deploy create --service mapstructure-tagged-pointer-map-multi --artifact sim://artifacts/compile_463bbac4f41e1f09c63a105241460509 --env mapstructure-tagged-pointer-map-multi-test`
- request-id：`mapstructure-tagged-pointer-map-multi-ci-deploy-463bbac4`
- task_id：`deploy_69c2c3bf8a0a19cd8cf0586c8ea24662`
- artifact：`sim://artifacts/compile_463bbac4f41e1f09c63a105241460509`
- service：`mapstructure-tagged-pointer-map-multi`
- env：`mapstructure-tagged-pointer-map-multi-test`

## 结果

- 终态：succeeded（validate/provision/rollout/healthcheck 全部 succeeded）
- deployment：`sim://deployments/deploy_69c2c3bf8a0a19cd8cf0586c8ea24662`
- healthy：true
- service/artifact/env 与提交一致

## 结论

用本轮有效 artifact 完成 dev_sim deploy，service/env 正确、任务 succeeded、healthy=true。deploy 判为 **passed**。
