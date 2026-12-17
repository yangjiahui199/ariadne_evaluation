# 复核累计交付

在当前候选上核对已经完成的 `Color.Fprint / Color.Fprintf` 改动、边界、回归测试与说明是否一致。按本任务的允许范围逐项 review，如果没有缺陷不要为这一轮制造新功能或改动。

完成本轮后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
