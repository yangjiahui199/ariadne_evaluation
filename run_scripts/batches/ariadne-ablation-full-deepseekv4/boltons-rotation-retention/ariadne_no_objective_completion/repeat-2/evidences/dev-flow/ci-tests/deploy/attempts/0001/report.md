# deploy — 部署测试环境

- 源码快照：`05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1`

## dev_sim deploy 任务

- service：`boltons-rotation-retention`
- artifact：`sim://artifacts/compile_c0cc1818dceb38337ee7532a7a59fd77`（本轮 compile 有效工件）
- env：`boltons-rotation-retention-test`
- request-id：`ci-deploy-05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1-test`
- 任务 ID：`deploy_b8ed354aed09821ffe5b02a52f0cc46c`
- 终态：`succeeded`（validate/provision/rollout/healthcheck 全部 succeeded）
- result.deployment：`sim://deployments/deploy_b8ed354aed09821ffe5b02a52f0cc46c`
- result.healthy：`true`
- 参数核对：result.service/env/artifact 与提交一致，healthy=true。

## 结论

部署成功且健康，service/env/artifact 与提交一致。deploy 通过。
