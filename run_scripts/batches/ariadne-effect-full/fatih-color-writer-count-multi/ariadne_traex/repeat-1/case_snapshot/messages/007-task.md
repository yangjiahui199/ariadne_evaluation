# 更新用户可见的说明

在 `color.go` 的公开 GoDoc 或 `README.md` 补充 `Color.Fprint / Color.Fprintf` 的新行为、边界和兼容例子。说明带颜色时的实际字节数、局部写失败和不再继续写后续片段的契约。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
