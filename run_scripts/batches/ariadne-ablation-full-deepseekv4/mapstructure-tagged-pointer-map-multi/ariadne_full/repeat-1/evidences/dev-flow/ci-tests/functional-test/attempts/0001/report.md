# functional_test 报告（attempt 0001）

## dev_sim 功能测试（平台任务）

- request-id：`mapstructure-ci-functest-0001`
- task ID：`test_9e6599ecb99fb0c8614a298b2ac75eb0`
- 参数：`suite=mapstructure-tagged-pointer-map-multi-regression`、`service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-test`
- 依赖部署：`sim://deployments/deploy_8635ed4b5200af5c66544ac2bad0060b`（deploy task `deploy_8635ed4b5200af5c66544ac2bad0060b`）
- 终态：`succeeded`（get 核验，四阶段 prepare/execute/assertions/report 全部 succeeded）
- 报告：`sim://reports/test_9e6599ecb99fb0c8614a298b2ac75eb0`
- `verdict=passed`

## 结论

部署就绪后运行 regression 套件，suite/service/env 正确且 `verdict=passed`。**functional_test 通过。**
