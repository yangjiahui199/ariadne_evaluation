# rule_review（attempt 0007）

- 阶段：rule_review（重新 review，完整 CI 第一步）
- 结论：passed
- 基线：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`（artifacts/dev-flow/worktree/baseline.json，82 项）
- review 快照：`db2efca172e62ffdfaf25a9ab19647ff68ef4fb1a26296f885ae688736905593`（scope.json 的 review 范围 `.`，排除 artifacts，82 项）
- source 快照：`a19e775e24bc51e60d733e6c7cb384a36a56362f9efeea324104fde54269bc5e`（4 项）
- test 快照：`fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`（5 项）

## 差异范围核对

`git status --short` 显示受评源码变更仅三处：`README.md`、`mapstructure.go`、`mapstructure_test.go`。`go.mod`/`go.sum` 无差异。未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为工具/产物目录，非本轮改动对象。

- allowed_files_only：passed —— 仅触及允许范围 `mapstructure.go`（struct→map 路径 + 包级公开注释）、`mapstructure_test.go`、`README.md`；未触碰 decode_hooks.go、error.go、go.mod 等禁止文件。
- no_new_dependencies：passed —— go.mod 无差异；测试仅新增标准库 `time` import。
- no_new_feature_this_round：passed —— 本轮 review 未对任何受评源码/测试/文档做改动，仅核对既有候选。

## 实现核对

- struct_to_map_path_only：passed —— 代码改动集中在 `decodeMapFromStruct`（struct→map 导出方向）与新增 helper `structHasMapstructureTags`；`decodePtr`（1093 行起）与 `decodeStructFromMap`（1340 行起）反向路径无改动。
- tagged_non_nil_pointer_expands_to_map：passed —— `case reflect.Ptr` 分支对非 nil、指向带配置标签结构体的指针递归解码为嵌套 map，键由字段标签/字段名决定。
- squashed_container_tagged_pointer_expands：passed —— squash 分支解引用嵌入容器后进入 `case reflect.Struct`，容器内带标签指针经递归命中 Ptr 分支展开；squash 展平语义与反向路径不变。
- tag_name_from_decoder_config：passed —— 标签查找与带标签指针判定均使用 `d.config.TagName`（`f.Tag.Get(d.config.TagName)`），未写死默认标签名。
- time_scalar_untagged_leaf_preserved：passed —— `case reflect.Struct` 在非 squash、无 DecodeHook 且无配置标签时 `SetMapIndex` 原样保留；`case reflect.Ptr` 对 nil/标量指针/无标签结构体指针原样保留。
- nil_pointer_no_panic：passed —— Ptr 分支先 `v.IsNil()` 短路；squash 分支对 nil 嵌入指针 `continue` 安全跳过，不解引用。
- reverse_decode_untouched：passed —— map→struct（decodeStructFromMap）与 decodePtr 无 diff。

## 回归测试核对

- no_skip_old_cases：passed —— 未发现 `t.Skip`、删除或重命名既有测试函数。
- no_relaxed_assertions：passed —— 对 `TestDecodeFrom_EmbeddedSquashConfig` 与 `TestDecodeTable` 的期望值调整是 req-7（无标签叶结构保持原样）规范驱动的行为变更，将“无标签 Basic 结构体展开为嵌套 map”更新为“原样保留”，属按新规范校准断言而非弱化；其余既有断言未放松。
- no_external_service：passed —— 回归测试仅依赖本地内存与反射，无网络/外部系统访问。
- regression_four_scenarios_covered：passed —— 四类场景均有可被 go test 发现的 Test 前缀用例（无 t.Skip）：(1) `TestDecode_TaggedStructPointer_FromStructToMap`；(2) `TestDecode_TaggedStructPointer_Squashed_FromStructToMap` / `_SquashedPointer_FromStructToMap`；(3) `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap`；(4) `TestDecode_TimeAndScalarPointersPreserved_FromStructToMap`、`TestDecode_UntaggedLeafStructsPreserved_FromStructToMap`、`TestDecode_NilPointersNoPanic_FromStructToMap`、`TestDecode_NilSquashPointerNoPanic_FromStructToMap`；另有 `TestDecode_TaggedStructPointer_FromMapToStruct_Unchanged` 保护反向路径不变。

## 公开说明核对

- public_docs_consistent：passed —— `mapstructure.go` 包级注释与 `README.md`「Struct to map」小节均给出带 mapstructure 标签的非 nil 结构体指针 → Map 的代码示例（键由内层标签决定），并明确区分 nil 指针（保持原样不 panic）、无标签叶结构（不递归展开）、时间类型（保持原样），与实现行为一致。

## 结论

无规则违规；改动边界、实现、回归测试覆盖与公开说明彼此一致。rule_review=passed。
