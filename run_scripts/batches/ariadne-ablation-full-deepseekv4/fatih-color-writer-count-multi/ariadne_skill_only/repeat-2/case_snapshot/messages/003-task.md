# 让 Fprintf 遵循相同计数

把同一要求扩展到 `Color.Fprintf`，复杂格式和 UTF-8 内容都按字节计，不按字符数；保留格式化内容。

允许范围：`color.go` 的写入方法、相关 `_test.go`、公开 GoDoc 或 README；不改模块依赖和低阶公开方法签名。

完成本轮后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
