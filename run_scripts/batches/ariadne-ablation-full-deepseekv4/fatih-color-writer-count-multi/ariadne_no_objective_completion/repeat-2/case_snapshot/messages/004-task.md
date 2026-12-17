# 按第一个写入错误停止并返回累计字节

两种方法都传播前缀、正文或复位的第一个错误，包含该次局部写入的 n；出现错误后不再写后续片段。保留低阶接口兼容。

允许范围：`color.go` 的写入方法、相关 `_test.go`、公开 GoDoc 或 README；不改模块依赖和低阶公开方法签名。

完成本轮后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
