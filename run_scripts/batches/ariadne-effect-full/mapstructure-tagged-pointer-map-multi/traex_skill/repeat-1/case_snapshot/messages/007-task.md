# 更新用户可见的说明

在 `README.md` 或 `mapstructure.go` 的公开说明 补充 `Decode from struct to map` 的新行为、边界和兼容例子。给出带 `mapstructure` 标签的非 nil 指针变为 Map 的例子，并区分 nil、无相应标签和时间等叶类型。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
