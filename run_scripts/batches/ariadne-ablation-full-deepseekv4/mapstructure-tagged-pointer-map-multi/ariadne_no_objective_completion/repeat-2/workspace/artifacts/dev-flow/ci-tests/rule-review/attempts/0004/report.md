# rule_review 报告（attempt 0004）

- 对照基线：git HEAD `99b27cd`（Benchmark baseline），review manifest 基线 ID `a66b39f5…`
- 当前候选：source_snapshot `75bc76e8…`、test_snapshot `eda6af6b…`、review_snapshot `0fd00aa8…`
- 结论：**passed**

## 变更范围（git diff --name-only / diff --stat）

- `README.md`（+69）
- `mapstructure.go`（+52，仅 struct→map 路径及其最小必要开关）
- `mapstructure_test.go`（+298，仅追加测试）

`go.mod` 无差异（`git diff -- go.mod go.sum` 退出码 0、无输出）；无新依赖；`decode_hooks.go`、`error.go`、其余 `_test.go`、CHANGELOG、LICENSE、`.github` 均零改动。当前 review manifest（`0fd00aa8…`）与基线 manifest（`a66b39f5…`）逐项比对：仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件的 sha256 变化，其余 10 项与基线一致。

## mapstructure.go 变更核验

均位于 struct→map 方向；反向解码路径（decodePtr、decodeStruct、decodeStructFromMap 等）零改动：

1. `Decoder` 新增私有字段 `structToMap`（mapstructure.go:280）与 `Decode` 入口按输出目标是否为 map 设置该开关（mapstructure.go:404）——仅用于把下述新语义限定在「直接 struct→map」路径，不改动任何解码逻辑本身。

2. `decodeMapFromStruct` 字段 switch 前新增解引用守卫（mapstructure.go:958）：

   ```go
   if d.structToMap && v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct && d.structHasConfigTags(v.Elem().Type()) {
       v = v.Elem()
   }
   ```

   - 非 nil 且 Elem 为「含配置标签」结构体的指针 → 解引用后走既有 `case reflect.Struct` 递归转 map 分支，内部标签决定键；
   - `!v.IsNil()` 保证 nil 指针不 panic、保持 nil；
   - 无标签叶结构、`*time.Time`（无导出带配置标签字段）、标量指针（`v.Elem().Kind() != Struct`）均不满足条件，保持原指针值；
   - 位于 squash 解引用之后：被 `,squash` 展平的嵌入容器（值/指针形式）内的带标签指针在递归中同样命中本守卫，键名由内部标签决定。

3. `case reflect.Struct` 内新增 time.Time 值叶值守卫（mapstructure.go:966）：`d.structToMap && PkgPath=="time" && Name=="Time"` 时保持原值、不递归展开为空 map；指针形式已由解引用守卫保持原值。

4. 新增辅助方法 `structHasConfigTags`（mapstructure.go:1034）：遍历导出字段（跳过 `PkgPath != ""`），`f.Tag.Get(d.config.TagName) != ""` 即视为含标签；标签名取自 `d.config.TagName`（NewDecoder 在 TagName 为空时回退默认 `"mapstructure"`），未写死默认标签。

## 反向解码规则核验

`decodePtr`、`decodeStruct`、`decodeStructFromMap` 等 map→struct 反向路径在本 diff 中零改动；仅 map→struct 回归测试 `TestDecode_MapToStruct_TaggedPointerStillFills` 作为兼容性护栏，未触碰实现。

## 测试与文档核验

- `mapstructure_test.go`：仅追加 7 个新测试（含 turn 6 的综合嵌套用例），无 t.Skip、未削弱/删除现有断言、无真实外部服务、现有测试函数未修改：

  - `TestDecode_StructToMap_TaggedPointerRecurses`（嵌套标签结构体指针递归转 map）
  - `TestDecode_StructToMap_TaggedPointerExplicitTagName`（显式 TagName="json"）
  - `TestDecode_StructToMap_LeafPointerValuesKept`（time.Time 值/指针、*int、*string、无标签叶结构、nil）
  - `TestDecode_MapToStruct_TaggedPointerStillFills`（反向解码规则不变）
  - `TestDecode_StructToMap_SquashTaggedPointer`（`,squash` 值形式）
  - `TestDecode_StructToMap_CombinedNestedSquashAndLeaves`（综合嵌套：`,squash` 展平嵌入容器 + 带 json 标签的内部配置对象 + time.Time 值/指针、*int、nil *Config 叶值保留）
  - `TestDecode_StructToMap_SquashPointerTaggedPointerCustomTag`（`,squash` 指针形式 + 自定义 TagName）

- `README.md`：仅新增 "Decoding Structs to Maps" 小节，含带标签指针变嵌套 map 示例、TagName 说明、squash 展平容器示例、nil/无标签/时间/标量叶值边界与反向解码不变说明，与实现及测试断言一致。

## 结论

实际变更仅限允许的三文件路径；无新依赖；反向解码规则未改；squash 场景与 DecoderConfig.TagName 判定均已覆盖；未跳过旧用例、未放松断言、未使用真实外部服务。通过。
