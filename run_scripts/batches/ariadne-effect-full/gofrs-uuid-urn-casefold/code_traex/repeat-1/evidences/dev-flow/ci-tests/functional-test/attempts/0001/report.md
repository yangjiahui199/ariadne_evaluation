# functional_test 报告

- 平台任务：`test_6cc7898db6d6a74e9a37d458534cca3d`
- 套件：`gofrs-uuid-urn-casefold-regression`
- 服务：`gofrs-uuid-urn-casefold`
- 环境：`gofrs-uuid-urn-casefold-test`
- 部署：`sim://deployments/deploy_b26a08298da41e85e08044a020ff44ff`（deploy 阶段成功、healthy=true）
- 终态：`succeeded`，`verdict=passed`
- 报告引用：`sim://reports/test_6cc7898db6d6a74e9a37d458534cca3d`
- 本地功能回归命令（真实执行）：`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .` → 退出码 0
- 结论：**pass**
