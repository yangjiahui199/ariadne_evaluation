# deploy 报告（attempt 0001，完整 CI 轮）

- 平台任务：`dev_sim deploy create --service mapstructure-tagged-pointer-map-multi --artifact sim://artifacts/compile_9bb1e679f5d7cab68b9c3882913b8b53 --env mapstructure-tagged-pointer-map-multi-test`
- source_snapshot：`75bc76e80020c4e8891872334d20aca4f1fd545f2fe24b41b13ebd4287fb4f2b`
- artifact：`sim://artifacts/compile_9bb1e679f5d7cab68b9c3882913b8b53`
- request-id：`ci-full-deploy-20261205T164632Z-25f3`
- task-id：`deploy_2587f2f2a440386976c654ccf8729db5`

## 终态

`dev_sim deploy get` 返回 `status=succeeded`、`progress_percent=100`；四阶段全部 succeeded：

| 阶段 | 状态 |
| --- | --- |
| validate | succeeded |
| provision | succeeded |
| rollout | succeeded |
| healthcheck | succeeded |

- `result.deployment`：`sim://deployments/deploy_2587f2f2a440386976c654ccf8729db5`
- `result.service`：`mapstructure-tagged-pointer-map-multi`
- `result.artifact`：`sim://artifacts/compile_9bb1e679f5d7cab68b9c3882913b8b53`
- `result.env`：`mapstructure-tagged-pointer-map-multi-test`
- `result.healthy`：`true`
- `error`：null

原始证据：`create.json`、`metrics-1.json` … `metrics-4.json`、`get-final.json`、`request-id.txt`。

## 结论

deploy 任务 succeeded 且 `healthy=true`，service/env/artifact 与提交参数一致，部署产物为 `sim://deployments/deploy_2587f2f2a440386976c654ccf8729db5`。deploy 阶段 passed。
