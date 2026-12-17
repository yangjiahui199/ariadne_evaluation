# functional_test 报告（attempt 0002）

- 阶段: functional_test
- 状态: passed
- source_snapshot: `e6c55ab138b1a2d7dba8770f2d206e28a99baf3b0d908e09a3c1a4f20eaed3ec`

## 本地功能验证

- 命令：`go test -count=1 ./...`
- 退出码：0
- 结果：全部测试通过

## 模拟功能测试任务

- 命令：`dev_sim test create --suite mapstructure-tagged-pointer-map-multi-regression --env mapstructure-tagged-pointer-map-multi-test --service mapstructure-tagged-pointer-map-multi`
- request-id：`mapstructure-tagged-pointer-map-multi-ci-test-69c2c3bf`
- task_id：`test_91d7a640ce1041008afe96a1256dee49`
- suite：`mapstructure-tagged-pointer-map-multi-regression`
- service：`mapstructure-tagged-pointer-map-multi`
- env：`mapstructure-tagged-pointer-map-multi-test`
- 对应部署：`sim://deployments/deploy_69c2c3bf8a0a19cd8cf0586c8ea24662`
- 终态：succeeded（prepare/execute/assertions/report 全部 succeeded）
- verdict：passed
- report：`sim://reports/test_91d7a640ce1041008afe96a1256dee49`

## 结论

本轮 `go test -count=1 ./...` 成功，且对对应部署的 `mapstructure-tagged-pointer-map-multi-regression` 套件运行成功（verdict=passed）。functional_test 判为 **passed**。
