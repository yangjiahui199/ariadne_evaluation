# functional_test 报告（attempt 0001）

## 本地功能命令（必做）

- 命令：`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`
- 退出码：0
- 输出：`ok  	github.com/BurntSushi/toml	0.305s`

## dev_sim test

- suite：`burntsushi-toml-float-exponent-regression`
- env：`burntsushi-toml-float-exponent-test`
- service：`burntsushi-toml-float-exponent`
- 部署：`sim://deployments/deploy_34f895a6e0d007b4117b52ae177b60cf`（本轮 deploy 产物）
- request-id：`ci-burntsushi-toml-test-58a00a47-0001`
- task id：`test_23cb31c13610e51b987bfdeedbac1ff8`
- 终态：`succeeded`（progress 100%）
- verdict：`passed`
- report：`sim://reports/test_23cb31c13610e51b987bfdeedbac1ff8`
- 阶段：prepare/execute/assertions/report 全部 succeeded
- 原始 get 响应：`functional-test/attempts/0001/get-final.json`

结论：**passed**。
