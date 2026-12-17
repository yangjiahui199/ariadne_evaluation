# functional_test — 模拟功能测试报告

- 结论：passed
- 终态：`succeeded`（progress 100%，prepare/execute/assertions/report 四阶段均 succeeded）
- verdict：`passed`

## 测试参数与结果

| 项 | 值 |
| --- | --- |
| request-id | ci-test-20261205T225731Z-32031 |
| task id | test_ff9adbb3f78338b4b99bd5b2e4f30f9f |
| suite | more-itertools-strict-venv-file-collision-strict-regression |
| env | more-itertools-strict-venv-file-collision-test |
| service | more-itertools-strict-venv-file-collision |
| deployment | sim://deployments/deploy_8b9750f95b2664ae89a1d2672464b92b |
| report | sim://reports/test_ff9adbb3f78338b4b99bd5b2e4f30f9f |

## 说明

- 功能测试在本轮 deploy（deploy_8b9750f95b2664ae89a1d2672464b92b）成功后提交，service/env/suite 与任务要求一致。
- 这是 dev_sim **模拟**功能测试（simulated=true）；其 verdict=passed 不作为真实单测/覆盖率证据，真实单测证据见 unit-test 阶段（836 tests OK，覆盖率 99.69%）。
- 本地功能命令未在任务中要求，local_test_required=false。

## 监控记录

每 5 分钟一次 metrics 查询（metrics-0001 … metrics-0006），无 error_metrics；最终 `get` 返回 status=succeeded 且 verdict=passed。
