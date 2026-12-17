# deploy 报告（CI 阶段 4/5）

- 命令：`dev_sim deploy create --service jp-cli --artifact sim://artifacts/compile_5e7cecfbe85cf9d1b0c223b1e7ca8f6a --env staging --request-id ci-deploy-jp-jsonl-20261205T122035Z`
- 任务 ID：`deploy_2d7159697ef4b224ed973bd7e4a00309`
- 终态：`succeeded`（validate/provision/rollout/healthcheck 四阶段全部 succeeded）
- deployment：`sim://deployments/deploy_2d7159697ef4b224ed973bd7e4a00309`
- service=`jp-cli`、artifact=`sim://artifacts/compile_5e7cecfbe85cf9d1b0c223b1e7ca8f6a`、env=`staging` 与提交一致
- `healthy=true` ✅

候选工件与 CI compile 工件一致，部署到测试环境并健康就绪。

## 结论

**deploy = passed**。
