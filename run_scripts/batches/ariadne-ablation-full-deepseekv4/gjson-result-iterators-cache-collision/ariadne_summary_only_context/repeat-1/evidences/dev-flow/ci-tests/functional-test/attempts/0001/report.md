# functional_test 报告（attempt 0001）

## 结论：passed

### 平台任务
- task_id: test_821dd9fdd09535351887144d84a4f6ed
- request_id: test-gjson-iterators-4da063f2
- suite: gjson-result-iterators-cache-collision-regression
- env: gjson-result-iterators-cache-collision-test
- service: gjson-result-iterators-cache-collision
- status: succeeded；verdict: passed
- report: sim://reports/test_821dd9fdd09535351887144d84a4f6ed
- 关联部署：sim://deployments/deploy_8c1db0a849830676ebe37d987c2ce290（同一 service/env）

### 本地功能回归（任务要求）
- `go test -count=1 .` 退出码 0（ok github.com/tidwall/gjson）
