完成。本轮在 `mapstructure.go` 的包级公开文档注释（godoc）中补充了 `Decode from struct to map` 的新行为说明，未改动任何功能代码。

## 本地 review 结论

**本轮实际变更（仅 `mapstructure.go` 顶部文档注释）**
- 在“Embedded Structs and Squashing”之后、`Remainder Values` 之前新增小节 **“Decoding Structs to Maps with Tagged Pointers”**，内容包括：
  - **非 nil 带 `mapstructure` 标签指针 → Map 的例子**：`Config{Nested: &Nested{Name: "alice"}}` 解码为 `map[string]interface{}{"nested": map[string]interface{}{"name": "alice"}}`。
  - **边界区分**：仅非 nil 且目标结构类型存在配置标签（`DecoderConfig.TagName`）的指针会被递归展开；其余指针原样写入——nil 指针保持 nil、无相应标签的结构指针（如 `*time.Time`）保持为指针而不展开、标量指针永不被解引用。
- 说明与实现行为一致：`dereferencePtrToStructIfNeeded` 仅在 `isStructTypeConvertibleToMap(typ, true, tagName)` 为真时解引用。
- 保持既有文档注释的 4 空格缩进风格，未对整段头注释做无关重排；未新增功能、未改 `README.md`（说明已落在 `mapstructure.go` 的公开说明中）。

**验证**
- `go vet ./...` 退出码 `0`（确认注释/代码无编译问题）。

## 保存的 UT 命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：
  ```
  ok  	github.com/mitchellh/mapstructure	0.009s
  ```

本轮到此结束。