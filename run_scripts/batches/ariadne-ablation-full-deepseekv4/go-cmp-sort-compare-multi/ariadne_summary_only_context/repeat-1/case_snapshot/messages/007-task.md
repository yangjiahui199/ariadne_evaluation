# 更新用户可见的说明

在 `cmp/cmpopts/sort.go` 的公开 GoDoc 补充 `cmpopts.SortSlices / SortMaps` 的新行为、边界和兼容例子。两种允许的签名、负值排序方向，以及切片稳定性与 map 全序要求说明正确。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
