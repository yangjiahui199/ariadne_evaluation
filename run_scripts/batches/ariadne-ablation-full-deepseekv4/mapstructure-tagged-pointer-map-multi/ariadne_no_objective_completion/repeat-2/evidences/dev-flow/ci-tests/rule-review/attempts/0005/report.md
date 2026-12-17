# rule_review 报告（attempt 0005，turn 6 文档轮）

- 对照基线：git HEAD `99b27cd`（Benchmark baseline），review 基线 ID `a66b39f5…`
- 当前候选：source_snapshot `75bc76e8…`、test_snapshot `eda6af6b…`、review_snapshot `0fd00aa8…`（均与 attempt 0004 一致，工作区内容自上一轮无变化）
- 结论：**passed**

## 文档变更范围核验

本轮要求核对文档变更仅限 `README.md` 与 `mapstructure.go` 的公开说明。逐项核对：

- `README.md`（+69）：新增 "Decoding Structs to Maps" 小节，含：
  - 带 `mapstructure` 标签的非 nil 指针递归转嵌套 Map 的示例（`Outer.Inner *Inner` → `"inner": {"name": "alice"}`）；
  - `DecoderConfig.TagName` 决定内部键名的说明（如 `"json"`）；
  - `,squash` 展平嵌入容器（值/指针形式）内带标签指针递归转 Map 的示例；
  - 兼容边界：nil 指针保持 nil 且不 panic、`time.Time`（值/`*time.Time`）保持原值不展开为空 map、无配置标签的叶结构指针保持原指针值、标量指针（`*int`）保持原指针值；
  - 明确声明仅影响 struct→map 方向，map→struct 解码不变。
- `mapstructure.go` 的公开说明（godoc 注释）：`Decoder.structToMap` 字段注释、`decodeMapFromStruct` 解引用守卫注释与 `time.Time` 值叶值守卫注释、`structHasConfigTags` 方法注释，均与 README 小节和实际行为一致。

文档未出现在其他文件（`CHANGELOG.md`、`decode_hooks.go`、`error.go` 等均零改动）。

## 变更范围与规则核验

`git diff --name-only` 仍仅三文件：`mapstructure.go`、`mapstructure_test.go`、`README.md`。review manifest 与基线逐项比对，仅此三个文件的 sha256 变化，其余 10 项与基线一致。

- `go.mod` 无差异（`git diff -- go.mod go.sum` 无输出）；无 `go.sum`；未新增任何依赖（测试仅引入标准库 `time`）。
- 功能代码：`mapstructure.go` 内仅 struct→map 路径及最小必要开关（`structToMap` 字段、`Decode` 入口按输出目标是否为 map 设置开关、`decodeMapFromStruct` 解引用守卫与 `time.Time` 值叶值守卫、`structHasConfigTags` 辅助方法）。这些为 turn 1–4 已在允许范围内落地的既有实现，本轮未新增功能代码。
- 反向 map→struct 解码规则未改：`decodePtr`、`decodeStruct`、`decodeStructFromMap` 等反向路径零改动；`structToMap` 仅当输出目标为 map 时为 true，struct→struct 中间态与 map→struct 行为保持不变。兼容性护栏 `TestDecode_MapToStruct_TaggedPointerStillFills` 仍在。

## 结论

文档变更仅限 `README.md` 与 `mapstructure.go` 公开说明，内容与实现及测试断言一致；无新增依赖；反向解码规则未变；无 t.Skip、未放松断言、未使用真实外部服务。通过。
