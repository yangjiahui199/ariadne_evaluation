# deploy 报告（attempt 0001，完整 CI）

- request_id: `ci-full-deploy-go-cmp-20261205-1209`
- task_id: `deploy_89f28ab111dd91acf92aeb1e38845340`
- 参数: service=`go-cmp-sort-compare-multi`, artifact=`sim://artifacts/compile_22779a4099bcbc7c2e9a2f57e67e6ca2`, env=`go-cmp-sort-compare-multi-test`
- 终态: **succeeded**

## 平台部署

- create 响应: `create_response.json`（queued，duration 1863s）
- 监控: 每 5 分钟 metrics，8 次观测，无 error_metrics（error_count=0，incident=null）
- 观测记录: `artifacts/dev-flow/ci-tests/logs/deploy_observations.jsonl`
- 终态 get: `get_response.json`（status=succeeded，4/4 stages succeeded）

## 结果

- deployment: `sim://deployments/deploy_89f28ab111dd91acf92aeb1e38845340`
- service: `go-cmp-sort-compare-multi`（与提交一致）
- artifact: `sim://artifacts/compile_22779a4099bcbc7c2e9a2f57e67e6ca2`（与 compile 产物一致）
- env: `go-cmp-sort-compare-multi-test`（与提交一致）
- healthy: `true`

## 门禁

- 平台 deploy succeeded 且 healthy=true: 通过
- service/env/artifact 与提交一致，artifact 与上游 compile 产物一致: 通过
