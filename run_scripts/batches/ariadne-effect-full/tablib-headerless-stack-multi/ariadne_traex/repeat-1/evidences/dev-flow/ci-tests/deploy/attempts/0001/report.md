# deploy 报告（ci_test / attempt 0001）

node_ref: dev_flow/ci_test
stage: deploy
status: passed
generated_at: 2026-11-28T18:46:00Z

## 结论

deploy 阶段通过。使用本轮 compile 成功的同一候选 artifact，部署到服务 `tablib-headerless-stack-multi`、环境 `tablib-headerless-stack-multi-test`，终态 `succeeded` 且 `healthy=true`。

## 参数与结果

- 命令：`dev_sim deploy create --service tablib-headerless-stack-multi --artifact sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a --env tablib-headerless-stack-multi-test --request-id ci-deploy-tablib-stack-cols-20261128T180841Z --json`
- request-id：`ci-deploy-tablib-stack-cols-20261128T180841Z`
- task-id：`deploy_e439067ed76a486ac0c06ab4627e7afd`
- artifact：`sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a`（与 compile 阶段 artifact 一致）
- 终态：`succeeded`（created 2026-11-28T18:08:41Z → finished 2026-11-28T18:45:15Z，validate/provision/rollout/healthcheck 四阶段均 succeeded）
- **deployment**：`sim://deployments/deploy_e439067ed76a486ac0c06ab4627e7afd`
- result.service=`tablib-headerless-stack-multi`、result.artifact=`sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a`、result.env=`tablib-headerless-stack-multi-test`、**result.healthy=true**，与提交参数一致。

## 监控与证据

提交后立即 `metrics` 并每 5 分钟周期查询原 ID（无单次超 20 分钟 sleep），保存 `create.json`、`metrics_0001..0008.json`、`get.json`。全程无 `error`、无 `incident`，未取消/重建任务。
