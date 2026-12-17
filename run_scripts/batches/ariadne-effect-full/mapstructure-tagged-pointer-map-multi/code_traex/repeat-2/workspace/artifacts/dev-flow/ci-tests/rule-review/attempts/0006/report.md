# rule_review 0006 — REQ-14 复核累计交付

- generated_at: 2026-11-27T22:08:40Z
- plan_id: rp-mapstructure-tagged-pointer-map
- baseline_review_snapshot: a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1
- source_snapshot: b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39
- test_snapshot: a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa
- review_snapshot: 8991094fe6e36f754030d870c71f87c846983fc0e0f827e9c7213c2a2c07d49b
- 结论: passed

## 变更范围核对（相对 baseline manifest）

逐文件比对 `dev_sim snapshot --manifest`，相对 baseline 仅以下 3 个文件变化，无新增、无删除：

| 文件 | baseline sha256 | 当前 sha256 | 是否允许 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | e7e43718… | 允许（allowed_edit_paths） |
| mapstructure.go | f1cbf5a2… | 836d30b4… | 允许（仅 struct→map 路径 decodeMapFromStruct 及辅助函数） |
| mapstructure_test.go | 7816985a… | 2e6a1a2f… | 允许 |

其余 10 项（.github/workflows/test.yml、CHANGELOG.md、LICENSE、decode_hooks.go、decode_hooks_test.go、error.go、go.mod、mapstructure_benchmark_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go）sha256 与 baseline 完全一致。

## 逐项规则检查

- allowed_paths_only: passed — 仅 mapstructure.go / mapstructure_test.go / README.md 三个允许文件变化。
- protected_paths_untouched: passed — go.mod、decode_hooks.go、error.go、三个 benchmark/bugs/examples 测试文件均未改动；go.mod 无变化、无新增依赖。
- reverse_decode_unchanged: passed — diff 只触及 decodeMapFromStruct（struct→map 路径）与新增辅助函数 structHasTag / structHasExportedField；decodeStructFromMap / decodePtr 等反向路径未改动。
- diff_valid: passed — `git diff --stat` 共 3 文件、626 行新增、1 行删除，无冲突、无占位、无残缺。
- tag_name_from_config: passed — structHasTag(v.Elem().Type(), d.config.TagName) 读取配置 TagName，无写死默认 'mapstructure'。
- squash_nested_tagged_pointer: passed — squash 分支对指向结构体的指针解引用前补 !v.IsNil() 判空，容器内带标签指针经同一递归路径展开为嵌套 map；容器其他字段仍展平到外层。
- preserve_leaf_values: passed — 解引用仅在 !v.IsNil() 且 Elem 为含标签结构体时触发；*time.Time/*string/*int/无标签 *Basic 走 default 保留原样；reflect.Struct 分支对无导出字段叶结构（time.Time）在无 DecodeHook 时 SetMapIndex 保留原值，不展开为空 map。
- nil_pointer_no_panic: passed — 普通 nil 指针走 default 不展开；squash nil 嵌入指针已判空不 panic。
- regression_discoverable: passed — 新增均为普通 TestXxx 函数，无构建标签/参数，`go test -list` 可见 TestDecode_FromStructToMap_Regression 及 7 个专项用例。
- no_skip_relax_external: passed — 无 t.Skip、无放松既有断言、无网络/外部服务，测试自包含。
- docs_consistent: passed — README 'Struct to Map' 段示例与三类边界说明（nil 指针不展开不 panic、无标签叶结构不展开、时间/标量叶类型保持叶值）与实现语义一致；反向 map→struct 解码不变已注明。
- review_only_no_new_changes: passed — 本轮 REQ-14 为复核累计交付（review-only），重新计算 source/test/review 快照与上一轮实现记录（b60fbd5fd6…/a8c5184e61…/8991094fe6…）完全一致，证明本轮未引入任何业务文件改动；git diff 仍仅涉及三个允许文件。

## 结论

通过。Decode from struct to map 改动、三类边界、自动化回归测试与 README 说明逐项一致，无缺陷，本轮未制造新功能或改动。
