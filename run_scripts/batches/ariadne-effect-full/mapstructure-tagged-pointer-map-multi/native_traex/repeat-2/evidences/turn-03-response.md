本轮已完成。

## 结论：实现无需改动 `mapstructure.go`

上一轮的实现已同时满足本轮两条要求，本轮做了验证与补测：

1. **squash 场景**：`decodeMapFromStructValue` 通过 `d.decode` 递归走 `decodeMapFromStruct`，其中新增的 `case reflect.Ptr` 天然会在被展平的嵌入容器内部展开带标签指针。我用值容器与指针容器（`*Container` + `,squash`）两种形态都实测验证过，均正确产生嵌套映射。
2. **自定义标签**：`hasConfigTags` 及所有标签读取均使用 `d.config.TagName`（`NewDecoder` 仅在为空时才默认 `"mapstructure"`），`grep` 确认逻辑里没有写死的标签名。

## 本轮实际变更

**`mapstructure_test.go`** — 新增 2 个用例：
- `TestDecode_TaggedStructPointer_FromStructToMap_Squash`：`Container` 嵌入 `,squash`，其内 `*Inner`（带标签）被递归转为 `{"inner":{"value":"nested"}}`，外层 `extra` 保留。
- `TestDecode_TaggedStructPointer_FromStructToMap_CustomTagName`：`DecoderConfig{TagName:"custom"}` 下，用 `custom` 标签决定键并展开指针。

**`README.md`** — 补充说明：squash 展平的嵌入结构体内同样适用，且标签名可由 `DecoderConfig.TagName` 配置。

## 本地 review
- 变更仍限定在允许范围；未引入依赖；未改反向解码规则。
- 临时验证文件已删除，工作树仅 `README.md`、`mapstructure.go`（上一轮）、`mapstructure_test.go` 三个改动文件。
- `gofmt -l mapstructure_test.go` 无输出（新增测试代码格式正确）；README 是 Markdown，不适用 gofmt（报 `#` 属预期）。

## 测试结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.012s`

按要求未执行模拟编译、部署、功能测试、AB 或 CD。