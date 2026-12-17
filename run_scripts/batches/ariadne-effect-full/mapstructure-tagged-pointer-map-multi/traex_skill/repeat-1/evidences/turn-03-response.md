完成。本轮结论：**代码逻辑在上一轮已满足“自定义标签”要求，本轮无需改动 `mapstructure.go`**；本轮补充了覆盖“squash + 自定义 TagName + 带标签指针”组合场景的测试，并做 review 与 UT。

## 本地 review 结论

**1. 按 `DecoderConfig.TagName` 而非写死默认标签 —— 已满足，无需改码**
- struct→map 路径 `decodeMapFromStruct` 的键名解析（`mapstructure.go:906`）与新增的解引用调用（`mapstructure.go:912`）均使用 `d.config.TagName`。
- 全文件唯一的 `"mapstructure"` 字面量位于 `NewDecoder`（`mapstructure.go:381`），是 TagName 为空时的文档化默认值，不是解码路径中的硬编码。
- `isStructTypeConvertibleToMap` / `dereferencePtrToStructIfNeeded` 均通过参数 `tagName` 判定标签，未写死 `"mapstructure"`。

**2. `,squash` 展平容器中的带标签指针递归转换 —— 已满足**
- 带标签的嵌入容器指针由 `dereferencePtrToStructIfNeeded` 解引用后走 `case reflect.Struct`；无标签的嵌入容器指针由 `,squash` 分支内既有的 `v.Kind()==Ptr && v.Elem().Kind()==Struct` 解引用。两种路径最终都进入递归并按内部标签生成键，随后 squash 合并进外层 map。
- 反向解码（`decodeStructFromMap`）未触碰，无依赖新增。

**3. 本轮实际变更（仅 `mapstructure_test.go`）**
- 新增类型 `BasicMapStructureCustomTag`、`NestedPointerWithMapstructureCustomTag`、`EmbeddedPointerSquashWithNestedMapstructureCustomTag`（使用 `custom` 标签）。
- 新增测试 `TestDecode_EmbeddedPointerSquashWithNestedMapstructure_FromStructToMap_CustomTag`：以 `TagName: "custom"` 解码一个被 `custom:",squash"` 展平的嵌入容器，容器内含带标签指针，断言递归得到 `{"vbar": {"vunique": "bar", "time": &vTime}, "Vunique": "foo"}`。
- `gofmt -l mapstructure_test.go` 无输出（格式干净）。

## 保存的 UT 命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：
  ```
  ok  	github.com/mitchellh/mapstructure	0.011s
  ```
- 新测试单独运行（`-run '..._CustomTag' -v`）：`PASS`，退出码 `0`。

本轮到此结束。