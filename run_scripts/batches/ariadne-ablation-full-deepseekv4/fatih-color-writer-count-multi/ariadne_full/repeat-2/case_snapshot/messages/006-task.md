# 新增本需求的自动化回归

为 `Color.Fprint / Color.Fprintf` 补上可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的回归。覆盖两个打印入口、启用和关闭颜色以及写入每阶段的错误。 不用跳过旧用例、放松断言或用真实外部服务。

完成本轮后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
