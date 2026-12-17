# 保护旧 less 和输入校验

现有 `func(T,T) bool` 用户不受影响；错误签名和类型化 nil 函数仍按原接口规则拒绝。

允许范围：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；若确有工具链需要，可更新 `go.mod` 的 Go 最低版本（只到 1.21，不加依赖）。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
