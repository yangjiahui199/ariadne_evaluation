本轮完成。仅更新 `util.go` 中 `Compare` 的公开 GoDoc，未新增任何功能。

## 变更内容
`util.go:45-56` 将 `Compare` 的文档注释从一行扩展为完整说明：

- **比较范围**：明确覆盖全部 16 字节。
- **比较语义**：逐字节按**无符号** 8 位值比较，首个不同字节决定结果，即无符号字典序。
- **结果约定**：`-1`（a < b）、`+1`（a > b）、`0`（a == b）。
- **非时间顺序**：明确「不按 UUID version bits 或 timestamp 排序」。
- **兼容例子**：给出用 `sort.Slice` + `Compare` 排序的用法示例。

实现逻辑（`for i := range a` 逐字节比较）未改动。

## 本地 Review
- GoDoc 与实现语义一致：实现逐字节比较 `byte`（Go 中为无符号 8 位），覆盖全部 16 字节，返回 -1/0/+1，且不读取 version/timestamp。
- 示例中的 `sort.Slice` 签名与标准库一致，可直接用于排序集成。
- 未改 UUID 表示、生成或解析，未引入新依赖或功能。
- `gofmt -l util.go util_test.go` 输出为空；`go vet ./...` 通过。

## 测试命令与结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/google/uuid	0.045s`

未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。