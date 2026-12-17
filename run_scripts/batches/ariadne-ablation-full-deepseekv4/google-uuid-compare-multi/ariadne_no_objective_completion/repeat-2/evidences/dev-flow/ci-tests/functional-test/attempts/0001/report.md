# functional_test 报告（attempt 0001，完整 CI）

- 结论：**passed**

## 功能测试参数

| 项 | 值 |
| --- | --- |
| suite | `google-uuid-compare-multi-regression` |
| service | `google-uuid-compare-multi` |
| env | `google-uuid-compare-multi-test` |
| 依赖部署 | `sim://deployments/deploy_8a9d20d1bc566a6d527f0b658d919afa`（本轮 deploy 产物，healthy=true） |
| request-id | `ci-test-8f594a3b-20261205-1323` |
| task_id | `test_92a400d84dcf1e395035a86affd193a8` |
| 终态 | succeeded（prepare/execute/assertions/report 四阶段均 succeeded） |
| verdict | passed |
| report | `sim://reports/test_92a400d84dcf1e395035a86affd193a8` |

## 结论

功能测试任务 succeeded 且 verdict=passed，suite/service/env 与提交一致。functional_test = passed。
