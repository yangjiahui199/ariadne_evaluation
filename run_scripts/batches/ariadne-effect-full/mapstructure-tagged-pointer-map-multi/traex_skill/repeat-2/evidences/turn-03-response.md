本轮完成。下面是实际变更的本地 review 与 UT 结果。

## 结论：两项需求均已满足，本轮无 `mapstructure.go` 改动

上一轮的实现已经天然覆盖本轮两点，无需改动解码逻辑：

1. **`,squash` 下的带标签指针**：squash 字段在 tag 解析阶段被解引用并走 `case reflect.Struct`，递归调用 `decodeMapFromStruct` 后，内部带标签指针命中上一轮新增的 `case reflect.Ptr`，因此被正确展开。
2. **按 `DecoderConfig.TagName` 而非写死默认标签**：`structTypeHasTags` 与 `decodeMapFromStruct` 均使用 `d.config.TagName`；`mapstructure.go` 的 struct→map 路径中无硬编码 `"mapstructure"` 字面量（仅默认值赋值处 `config.TagName = "mapstructure"` 与注释）。

本轮实际变更集中在测试与文档（均在允许范围内）：

- **`mapstructure_test.go`** 新增 3 个 UT：
  - `TestDecode_MapFromStruct_SquashWithTaggedPointer`：验证被 `,squash` 展平的嵌入容器内的带标签指针被递归转成 map。
  - `TestDecode_MapFromStruct_TaggedPointerCustomTagName`：`TagName: "custom"` 下 `custom:"value"` 触发展开，键由内部标签决定。
  - `TestDecode_MapFromStruct_TaggedPointerCustomTagNameIgnoresDefaultTag`：`TagName: "custom"` 时仅有 `mapstructure:"value"` 的指针保持原样，证明未写死默认标签。
- **`README.md`**：补充说明该行为同样适用于 `,squash` 展平的结构、并按 `DecoderConfig.TagName` 生效。

## 本地 Review 补充
- 新增测试均通过，反向解码（map→struct）未改动。
- `gofmt -l` 会标记 `mapstructure.go`，但这是 Go 1.24 对 Go 1.14 时代包级 doc 注释的自动重排版（`#` 标题风格）所致，属基线既有问题，与本次改动无关；我新增的代码与 `mapstructure_test.go` 均 gofmt 干净。

## UT 结果
命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/mitchellh/mapstructure	0.009s
```

新增用例逐条验证（`go test -count=1 -run 'TestDecode_MapFromStruct_' -v ./...`）退出码 `0`。本轮仅完成 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。