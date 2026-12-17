# 新增本需求的自动化回归

为 `Decode from struct to map` 补上可由 `go test -count=1 ./...` 实际发现并运行的回归。覆盖嵌套标签、squash、显式 TagName 和 nil/时间叶值。 不用跳过旧用例、放松断言或用真实外部服务。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
