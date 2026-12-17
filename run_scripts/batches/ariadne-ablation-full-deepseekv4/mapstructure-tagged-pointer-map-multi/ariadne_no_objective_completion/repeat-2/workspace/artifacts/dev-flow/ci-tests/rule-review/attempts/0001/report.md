# rule_review 报告（attempt 0001）

- 对照基线：git HEAD `99b27cd`（Benchmark baseline），review manifest 基线 ID `a66b39f5…`
- 结论：**passed**

## 变更范围（git diff --name-only）
- `README.md`（+40）
- `mapstructure.go`（+34，仅 struct→map 路径）
- `mapstructure_test.go`（+148，仅追加测试）

`go.mod` 无差异；无新依赖；`decode_hooks.go`、`error.go`、其余 `_test.go`、CHANGELOG、LICENSE、.github 均零改动。

## mapstructure.go 变更核验
仅两处，均位于 struct→map 方向：

1. `decodeMapFromStruct` 字段 switch 前新增守卫（mapstructure.go:949）：
   `v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct && d.structHasConfigTags(v.Elem().Type())` 时解引用 `v = v.Elem()`。
   - 非 nil 且 Elem 为带配置标签的结构体指针 → 走既有 `case reflect.Struct` 递归转 map 分支，内部标签决定键；
   - nil（`!v.IsNil()` 守卫）不 panic、保持 nil；
   - 无标签叶结构、`*time.Time`（无导出 mapstructure 标签字段）、标量指针（`v.Elem().Kind()!=Struct`）不满足条件，保持原指针值。
2. 新增辅助方法 `structHasConfigTags`（mapstructure.go:1006）：遍历导出字段（跳过 `PkgPath != ""`），`f.Tag.Get(d.config.TagName) != ""` 即视为含标签；使用 `d.config.TagName`，未写死默认标签。

## 反向解码规则核验
`decodePtr`（mapstructure.go:1025，map→struct 反向路径）在本 diff 中仅作为上下文出现，零改动；`decodeStruct`、`decodeStructFromMap` 等反向路径均未触碰。

## 测试与文档核验
- `mapstructure_test.go`：仅追加 4 个新测试（`TestDecode_StructToMap_TaggedPointerRecurses`、`TestDecode_StructToMap_TaggedPointerExplicitTagName`、`TestDecode_StructToMap_LeafPointerValuesKept`、`TestDecode_MapToStruct_TaggedPointerStillFills`），无 t.Skip、未削弱现有断言、无外部服务；现有测试函数未修改。
- `README.md`：仅新增 "Decoding Structs to Maps" 小节，描述与实现/测试一致。

## 结论
实际变更仅限允许的三文件路径；无新依赖；反向解码规则未改；未发现占位实现、冲突或残缺。通过。
