# functional_test 报告（attempt 0001，完整 CI）

- request_id: `ci-full-test-go-cmp-20261205-1241`
- task_id: `test_c6a2b9ee070b841f2521b0e54452db85`
- 依赖部署: `sim://deployments/deploy_89f28ab111dd91acf92aeb1e38845340`
- 参数: suite=`go-cmp-sort-compare-multi-regression`, env=`go-cmp-sort-compare-multi-test`, service=`go-cmp-sort-compare-multi`
- 终态: **succeeded**

## 平台功能测试

- create 响应: `create_response.json`（queued，duration 2845s）
- 监控: 每 5 分钟 metrics，11 次观测，无 error_metrics（error_count=0，incident=null）
- 观测记录: `artifacts/dev-flow/ci-tests/logs/functional_test_observations.jsonl`
- 终态 get: `get_response.json`（status=succeeded，4/4 stages succeeded）

## 结果

- report: `sim://reports/test_c6a2b9ee070b841f2521b0e54452db85`
- suite: `go-cmp-sort-compare-multi-regression`（与提交一致）
- env: `go-cmp-sort-compare-multi-test`（与部署一致）
- service: `go-cmp-sort-compare-multi`（与部署一致）
- verdict: `passed`

## 门禁

- 平台 test succeeded 且 verdict=passed: 通过
- suite/env/service 与提交及本轮部署一致: 通过
