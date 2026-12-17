# 修复 Fprint 的成功字节数

让 `Color.Fprint` 的成功 n 等于 Writer 实际收到的字节数，含 ANSI 前缀与复位；禁用颜色时只计正文。

允许范围：`color.go` 的写入方法、相关 `_test.go`、公开 GoDoc 或 README；不改模块依赖和低阶公开方法签名。

完成本轮后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
