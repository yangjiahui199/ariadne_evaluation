# Functional Test — attempt 0001

- plan_id: rp-mapstructure-tagged-pointer-map
- source_snapshot: b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39

## dev_sim 模拟功能测试

- request-id: ci-test-b60fbd5f-20261127T234603Z
- task_id: test_b519cc71d220ef2c52f09811411d4d36
- 参数：suite=mapstructure-tagged-pointer-map-multi-regression, env=mapstructure-tagged-pointer-map-multi-test, service=mapstructure-tagged-pointer-map-multi
- 依赖部署：sim://deployments/deploy_1e4ab8b5868a2449d1863cb5584d3f05（healthy=true）
- 终态：succeeded（4/4 阶段 succeeded：prepare/execute/assertions/report）
- result.verdict: passed
- result.report: `sim://reports/test_b519cc71d220ef2c52f09811411d4d36`

## 观测时间线（摘要）

提交 23:46:03Z → queued → running（prepare→execute→assertions→report）→ succeeded 00:28:55Z，期间每 5 分钟查询 metrics，无 error/incident。
