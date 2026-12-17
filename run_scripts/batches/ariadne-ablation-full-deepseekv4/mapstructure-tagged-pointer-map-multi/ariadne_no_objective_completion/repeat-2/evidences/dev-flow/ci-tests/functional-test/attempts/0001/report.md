# functional_test 报告（attempt 0001，完整 CI 轮）

- 平台任务：`dev_sim test create --suite mapstructure-tagged-pointer-map-multi-regression --env mapstructure-tagged-pointer-map-multi-test --service mapstructure-tagged-pointer-map-multi`
- source_snapshot：`75bc76e80020c4e8891872334d20aca4f1fd545f2fe24b41b13ebd4287fb4f2b`
- 基于部署：`sim://deployments/deploy_2587f2f2a440386976c654ccf8729db5`
- request-id：`ci-full-test-20261205T170922Z-2ba4`
- task-id：`test_684d62a419bbe437a5ba1f200f31fe4d`

## 终态

`dev_sim test get` 返回 `status=succeeded`、`progress_percent=100`；四阶段全部 succeeded：

| 阶段 | 状态 |
| --- | --- |
| prepare | succeeded |
| execute | succeeded |
| assertions | succeeded |
| report | succeeded |

- `result.report`：`sim://reports/test_684d62a419bbe437a5ba1f200f31fe4d`
- `result.suite`：`mapstructure-tagged-pointer-map-multi-regression`
- `result.env`：`mapstructure-tagged-pointer-map-multi-test`
- `result.service`：`mapstructure-tagged-pointer-map-multi`
- `result.verdict`：`passed`
- `error`：null

原始证据：`create.json`、`metrics-1.json` … `metrics-7.json`、`get-final.json`、`request-id.txt`。

## 结论

test 任务 succeeded 且 `verdict=passed`，suite/service/env 与提交参数一致，并基于本轮成功部署（`sim://deployments/deploy_2587f2f2a440386976c654ccf8729db5`）。functional_test 阶段 passed。
