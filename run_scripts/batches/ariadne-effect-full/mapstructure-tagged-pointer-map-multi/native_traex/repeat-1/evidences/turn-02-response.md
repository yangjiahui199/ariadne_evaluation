本轮完成。已实现 struct→map 路径的核心修复并通过本地 review 与 UT。

## 变更内容（仅 `mapstructure.go`）

1. `decodeMapFromStruct` 在 switch 前新增解引用逻辑（`mapstructure.go:943`）：当字段为非 nil 指针、指向 struct、且该 struct 类型内存在当前 `TagName` 的配置标签时，先 `v = v.Elem()`，再进入原有的 `reflect.Struct` 分支递归转成 map。
2. 新增包级辅助函数 `structHasTags`（`mapstructure.go:1486`）：判断 struct 类型是否有导出字段携带 `d.config.TagName` 标签，从而区分“带标签应展开”与“无标签叶类型（如 `time.Time`）应保留原指针”。

## 本地 review 结论

- 变更严格限定在 struct→map 路径（`decodeMapFromStruct`）与新增辅助函数，未触碰反向解码 `decodeStructFromMap` 等规则。
- 未引入任何依赖。
- 边界行为符合要求：
  - nil 指针：`!v.IsNil()` 守卫，不会 panic，保持原样。
  - 无标签的叶 struct / `time.Time` / 标量指针：不展开，保留原指针。
  - squash 容器：内部带标签指针仍被递归转换。
  - 自定义 `TagName`（如 `wire`）：通过 `d.config.TagName` 生效，未写死 `mapstructure`。

## 测试结果

用与验收一致的临时用例（带标签指针、squash+自定义标签、叶值/nil/反向解码）先行验证全部通过后已删除该临时文件，最终工作区仅 `mapstructure.go` 有改动。

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.009s`