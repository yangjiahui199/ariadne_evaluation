本轮要求的两点（squash 展平容器内的带标签指针、按 `TagName` 而非写死默认标签）在上一轮实现中已经覆盖，本轮复核确认无需新增代码改动。

## 复核结论

- **squash 路径**：`decodeMapFromStruct` 的 squash 分支已先将嵌入指针解引用为 struct（`mapstructure.go:924`）；其内部带标签的指针字段随后由新增的解引用逻辑递归转成 map。已验证嵌入容器 `*Group`（`wire:",squash"`）内的 `*struct{ Num int \`wire:"number"\` }` 被正确转换为 `{"nested": {"number": 44}}`。
- **自定义 TagName**：新增逻辑调用的是 `structHasTags(v.Elem().Type(), d.config.TagName)`，标签名取自 `DecoderConfig.TagName`，未硬编码 `mapstructure`。已验证 `TagName: "wire"` 下的直接指针与 squash 场景均通过。
- 未触碰反向解码规则，未引入依赖。

## 测试结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.009s`

工作区当前仅 `mapstructure.go` 有改动（临时验证文件已删除），无其他变更。