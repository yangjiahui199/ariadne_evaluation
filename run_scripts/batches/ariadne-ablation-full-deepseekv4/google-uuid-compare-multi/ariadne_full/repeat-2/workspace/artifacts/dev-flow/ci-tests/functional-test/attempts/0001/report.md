# functional_test 报告（attempt 0001）

## 提交参数

- suite：`google-uuid-compare-multi-regression`
- service：`google-uuid-compare-multi`
- env：`google-uuid-compare-multi-test`
- request-id：`ci-full-test-0001`
- task id：`test_fecb538ea02af8858c0d03a4e596ecc5`

## 终态

- 状态：`succeeded`
- 进度：`100%`
- 阶段：prepare / execute / assertions / report 全部 succeeded
- 报告（report）：`sim://reports/test_fecb538ea02af8858c0d03a4e596ecc5`
- verdict：`passed`
- error：`null`

## 依赖关系

本回归套件运行于 deploy 阶段成功部署之上：

- 部署（deployment）：`sim://deployments/deploy_1e2913f1f7ab649cc049c52e8ab034a1`
- artifact：`sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f`
- env：`google-uuid-compare-multi-test`

## 监控

按每 5 分钟周期查询 metrics（见 `metrics/0001.json` .. `0008.json`），无 error_metrics 故障，incident 始终为 null；终态以 `get` 核验为 succeeded 且 verdict=passed。

## 结论

**functional_test: passed**（suite/service/env 与提交一致，verdict=passed）。
