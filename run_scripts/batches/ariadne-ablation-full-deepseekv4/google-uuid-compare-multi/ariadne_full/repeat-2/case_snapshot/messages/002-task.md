# 公开 UUID 比较函数

添加包级 `Compare(a, b UUID) int`：逐字节按字典序比较，相等为 0，小于 -1，大于 +1。

允许范围：`util.go`，相关 `_test.go`，以及 `README.md` 或公开 GoDoc；不改 UUID 表示、生成或解析。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
