已完成累计交付复核，未发现缺陷，本轮未做任何新改动。

## 逐项 review 结论

**改动范围**：仅 `mapstructure.go`（struct→map 路径 + 公开说明 + 辅助函数）与 `mapstructure_test.go`（回归测试 + `time` 导入），符合允许范围；未引入依赖，未改动反向解码规则。

**代码一致性**
- `decodeMapFromStruct` 的解引用条件正确：`v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct && structHasTags(v.Elem().Type(), d.config.TagName)`，随后复用原有 `reflect.Struct` 分支递归展开。
- `structHasTags` 使用 `d.config.TagName`（非写死 `mapstructure`），并跳过不可映射的未导出字段。

**边界一致性**
- nil 指针：`!v.IsNil()` 守卫 → 不 panic，落入 default 保留为类型化 nil 指针（与文档“保持 nil 指针值”、测试断言一致）。
- 无标签 struct / `time.Time` / 标量指针：`structHasTags` 返回 false → 不展开，保留原始指针（与文档、测试一致）。

**回归测试与说明一致性**
- `TestDecode_StructToMap_NestedTaggedPointer` ↔ 文档“非 nil 带标签指针递归转 map”。
- `TestDecode_StructToMap_SquashWithCustomTagName` ↔ squash + 自定义 `TagName`。
- `TestDecode_StructToMap_TaggedPointerLeavesAndNil` ↔ nil/时间/标量叶值边界。
- 三个测试均通过 `t.Parallel()` + `reflect.DeepEqual`/指针相等断言，无跳过、无放松断言、无外部服务。

## 测试结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.013s`

当前工作区改动保持为：`mapstructure.go`、`mapstructure_test.go` 两文件，无其他变更。