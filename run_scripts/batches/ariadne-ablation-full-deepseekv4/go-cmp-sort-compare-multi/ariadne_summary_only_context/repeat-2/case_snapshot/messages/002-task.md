# 让 SortSlices 接受三路比较

先扩展 `SortSlices`，接受 `func(T,T) int`；负值表示小于，保留比较结果为零时的稳定顺序，不就地改原输入。

允许范围：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；若确有工具链需要，可更新 `go.mod` 的 Go 最低版本（只到 1.21，不加依赖）。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
