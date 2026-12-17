# rule_review 报告（attempt 0002）

- 对照基线：git HEAD `99b27cd`（Benchmark baseline），review manifest 基线 ID `a66b39f5…`
- 当前候选：source_snapshot `7930904a…`、test_snapshot `ee22e8c4…`、review_snapshot `4e16bde9…`
- 结论：**passed**

## 变更范围（git diff --name-only / diff --stat）

- `README.md`（+67）
- `mapstructure.go`（+34，仅 struct→map 路径）
- `mapstructure_test.go`（+224，仅追加测试）

`go.mod` 无差异；无新依赖；`decode_hooks.go`、`error.go`、其余 `_test.go`、CHANGELOG、LICENSE、`.github` 均零改动（当前文件 sha256 与基线 manifest 逐项一致）。

## mapstructure.go 变更核验

仅两处，均位于 struct→map 方向（反向解码路径零改动）：

1. `decodeMapFromStruct` 字段 switch 前新增守卫（mapstructure.go:949）：

   ```go
   if v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct && d.structHasConfigTags(v.Elem().Type()) {
       v = v.Elem()
   }
   ```

   - 非 nil 且 Elem 为「含配置标签」结构体的指针 → 解引用后走既有 `case reflect.Struct` 递归转 map 分支，内部标签决定键；
   - `!v.IsNil()` 守卫保证 nil 指针不 panic、保持 nil；
   - 无标签叶结构、`*time.Time`（无导出带配置标签字段）、标量指针（`v.Elem().Kind() != Struct`）均不满足条件，保持原指针值；
   - 该守卫位于 squash 解引用（mapstructure.go:926-928）之后：被 `,squash` 展平的嵌入容器（值形式 `Container` / 指针形式 `*Container`）先被解引用为结构体，再进入递归 struct→map，容器内字段的带标签指针在递归中同样命中本守卫并被展开，键名由内部标签决定。

2. 新增辅助方法 `structHasConfigTags`（mapstructure.go:1006）：遍历导出字段（跳过 `PkgPath != ""`），`f.Tag.Get(d.config.TagName) != ""` 即视为含标签；标签名取自 `d.config.TagName`（NewDecoder 在 TagName 为空时回退默认 `"mapstructure"`），未写死默认标签。

## 反向解码规则核验

`decodePtr`（mapstructure.go:1025）、`decodeStruct`、`decodeStructFromMap` 等 map→struct 反向路径在本 diff 中零改动；仅 map→struct 回归测试 `TestDecode_MapToStruct_TaggedPointerStillFills` 作为兼容性护栏，未触碰实现。

## 测试与文档核验

- `mapstructure_test.go`：仅追加 6 个新测试，无 t.Skip、未削弱现有断言、无外部服务、现有测试函数未修改：

  - `TestDecode_StructToMap_TaggedPointerRecurses`（递归展开 + 键名由内部标签决定，多层嵌套）
  - `TestDecode_StructToMap_TaggedPointerExplicitTagName`（显式 TagName="json"，不写死默认标签）
  - `TestDecode_StructToMap_LeafPointerValuesKept`（nil、无标签叶结构、*time.Time、*int 保持原值）
  - `TestDecode_MapToStruct_TaggedPointerStillFills`（反向解码规则不变）
  - `TestDecode_StructToMap_SquashTaggedPointer`（`,squash` 值形式容器内带标签指针递归展开）
  - `TestDecode_StructToMap_SquashPointerTaggedPointerCustomTag`（`,squash` 指针形式容器 + 自定义 TagName）

- `README.md`：仅新增 "Decoding Structs to Maps" 小节，含带标签指针变嵌套 map 示例、TagName 说明、squash 展平容器（值/指针形式）示例、nil/无标签/时间/标量叶值边界与反向解码不变说明，与实现及测试断言一致。

## 结论

实际变更仅限允许的三文件路径；无新依赖；反向解码规则未改；squash 场景与 DecoderConfig.TagName 判定均已覆盖；未发现占位实现、冲突或残缺。通过。
