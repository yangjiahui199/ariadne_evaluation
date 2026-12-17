本轮新增了 `Decode from struct to map` 的自动化回归测试（仅 `mapstructure_test.go`，并新增 `time` 导入）。

## 新增回归（均纳入 `go test -count=1 ./...`）

1. `TestDecode_StructToMap_NestedTaggedPointer` — 嵌套带标签指针被递归展开，内部标签决定键名。
2. `TestDecode_StructToMap_SquashWithCustomTagName` — `,squash` 展平的嵌入容器内、带自定义 `TagName: "wire"` 的指针被递归转换。
3. `TestDecode_StructToMap_TaggedPointerLeavesAndNil` — `*time.Time`、`*int`、无标签叶 struct 保留原指针；nil 指针不 panic 且为类型化 nil；带标签指针内部的 `*time.Time` 叶值同样保留。

## 本地 review 结论

- 全部改动限于允许范围（`mapstructure_test.go`），未跳过旧用例、未放松断言、未使用外部服务。
- 新增测试直接针对 struct→map 路径的新行为，覆盖嵌套标签、squash、显式 TagName、nil/时间叶值四点要求。
- `gofmt -l mapstructure_test.go` 为空（格式干净）。`mapstructure.go` 的 `gofmt -l` 非空是基线文档注释在 Go 1.24 gofmt 下的历史差异（`git show HEAD:mapstructure.go | gofmt -l` 同样报 `<standard input>`），非本次改动引入。

## 测试结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.009s`