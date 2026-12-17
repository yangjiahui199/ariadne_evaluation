本轮完成。结论：**无需改动 `mapstructure.go`** —— 上一轮的守卫条件已完整覆盖本轮要求；本轮实际变更仅为新增回归 UT（含 `time` 导入）。

## 需求 → 现有守卫对照（Review）

`mapstructure.go` 中 `case reflect.Ptr:` 的守卫为：
```go
if v.IsNil() || v.Elem().Kind() != reflect.Struct || !d.structTypeHasTags(v.Elem().Type()) {
    valMap.SetMapIndex(reflect.ValueOf(keyName), v)
    break
}
```
逐条对应：

- **时间（`*time.Time`）不展开**：`time.Time` 无任何导出字段，`structTypeHasTags` 返回 false → 保持原指针。无需在 `mapstructure.go` 引入 `time` 依赖。
- **标量指针（`*string`/`*int` 等）不解引用**：`v.Elem().Kind() != reflect.Struct` → 保持原指针。
- **无对应标签的叶结构不展开**：`!structTypeHasTags(...)` → 保持原指针。
- **nil 指针不 panic**：`v.IsNil()` 在 `||` 短路首位，`v.Elem()` 不会被调用；实测 nil `,squash` 指针返回错误而非 panic（reflect 对 nil 指针的 `Elem()` 返回零值，不 panic）。
- **map→struct 行为不变**：未触碰 `decodeStructFromMap` / 反向路径。

## 本轮实际变更
仅 `mapstructure_test.go`：
- 新增 `time` 导入。
- 新增 `TestDecode_MapFromStruct_ScalarPointer`：`*string` 保持原指针、值不变。
- 新增 `TestDecode_MapFromStruct_TimePointer`：`*time.Time` 保持原指针、值不变。

（`无标签叶结构` 与 `nil 指针` 已由上轮 `TestDecode_MapFromStruct_UntaggedPointerToStruct`、`TestDecode_MapFromStruct_NilPointerToStruct` 覆盖。）

## 校验
- `gofmt -l mapstructure_test.go` 无输出（格式干净）；`mapstructure.go` 的 gofmt 提示为 Go 1.24 对旧 doc 注释的自动重排版，属基线既有问题、与本次无关。
- `go vet ./...` 退出码 `0`。

## UT 结果
命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/mitchellh/mapstructure	0.009s
```

新增用例逐条验证（`go test -count=1 -run 'TestDecode_MapFromStruct_' -v ./...`）退出码 `0`。本轮仅完成 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。