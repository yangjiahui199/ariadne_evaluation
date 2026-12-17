# functional_test 报告（ci_test / attempt 0001）

node_ref: dev_flow/ci_test
stage: functional_test
status: passed
generated_at: 2026-11-28T19:24:00Z

## 结论

functional_test 阶段通过。在本轮 deploy 成功（`healthy=true`）后，`dev_sim test` 运行套件 `tablib-headerless-stack-multi-regression`，终态 `succeeded` 且 `verdict=passed`。

## 参数与结果

- 命令：`dev_sim test create --suite tablib-headerless-stack-multi-regression --service tablib-headerless-stack-multi --env tablib-headerless-stack-multi-test --request-id ci-ftest-tablib-stack-cols-20261128T184609Z --json`
- request-id：`ci-ftest-tablib-stack-cols-20261128T184609Z`
- task-id：`test_b77a2307c29e294f1fb010b4381db8be`
- 前置部署：`sim://deployments/deploy_e439067ed76a486ac0c06ab4627e7afd`（deploy 阶段，healthy=true）
- 终态：`succeeded`（created 2026-11-28T18:46:09Z → finished 2026-11-28T19:23:42Z，prepare/execute/assertions/report 四阶段均 succeeded）
- **report**：`sim://reports/test_b77a2307c29e294f1fb010b4381db8be`
- result.suite=`tablib-headerless-stack-multi-regression`、result.service=`tablib-headerless-stack-multi`、result.env=`tablib-headerless-stack-multi-test`、**result.verdict=passed**，与提交参数一致。

## 监控与证据

提交后立即 `metrics` 并每 5 分钟周期查询原 ID（无单次超 20 分钟 sleep），保存 `create.json`、`metrics_0001..0008.json`、`get.json`。全程无 `error`、无 `incident`，未取消/重建任务。功能测试结论不作为单元测试或覆盖率证据。
