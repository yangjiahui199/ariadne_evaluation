# 验证用作排序比较器且不改输入

将比较用于普通 UUID 排序；需反对称、可传递，不修改 UUID 值，也不改变原 `String` 的表示。

允许范围：`util.go`，相关 `_test.go`，以及 `README.md` 或公开 GoDoc；不改 UUID 表示、生成或解析。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
