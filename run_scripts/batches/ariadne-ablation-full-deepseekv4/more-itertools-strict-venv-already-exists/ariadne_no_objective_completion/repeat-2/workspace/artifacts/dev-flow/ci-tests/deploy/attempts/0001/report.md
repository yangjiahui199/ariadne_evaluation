# deploy 报告（attempts/0001）

- 提交：`dev_sim deploy create --service more-itertools-strict-venv-already-exists --artifact sim://artifacts/compile_1f98f1fc3796b8099ac19fabe5fa58a6 --env more-itertools-strict-venv-already-exists-test --request-id ci-deploy-splitinto-strict-20261205T171013Z`
- task ID：`deploy_0c49c7dc07cced84b5f8ff2c5bd4322e`
- 终态：**succeeded**（validate/provision/rollout/healthcheck 四阶段全部 succeeded）
- 结果：`healthy=true`，deployment=`sim://deployments/deploy_0c49c7dc07cced84b5f8ff2c5bd4322e`，service/env/artifact 与提交一致。

监控：每 5 分钟查询一次，全程 error_count=0、incident=null。
