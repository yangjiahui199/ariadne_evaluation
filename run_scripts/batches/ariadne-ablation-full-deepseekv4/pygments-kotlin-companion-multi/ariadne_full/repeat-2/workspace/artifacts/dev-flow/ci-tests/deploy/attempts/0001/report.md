# deploy 尝试 0001（turn 9 完整 CI 的 dev_sim 部署）

- 状态：passed（succeeded）
- request-id：`ci-r4-deploy-20261206`
- task ID：`deploy_7c8e64ad7648bb76b66b40d9aa2bacde`
- service：`pygments-kotlin-companion-multi`
- artifact：`sim://artifacts/compile_1f86e31f1b4f3635aa7bdbd596665b7a`（与 compile 成功 artifact 一致）
- env：`pygments-kotlin-companion-multi-test`

## 平台任务结果

- 终态：`succeeded`（finished_at `2026-12-06T09:11:24.295Z`）
- 四阶段全部 succeeded：validate → provision → rollout → healthcheck
- deployment：`sim://deployments/deploy_7c8e64ad7648bb76b66b40d9aa2bacde`
- healthy：`true`

## 结论

同一候选工件已成功部署到测试环境 `pygments-kotlin-companion-multi-test`，就绪（healthy=true），可运行回归套件。
