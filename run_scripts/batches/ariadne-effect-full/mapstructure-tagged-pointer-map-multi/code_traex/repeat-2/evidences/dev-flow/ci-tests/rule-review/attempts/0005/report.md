# rule_review 0005 — REQ-13 用户可见说明 + 累计变更复核

- generated_at: 2026-11-27T21:50:08Z
- plan_id: rp-mapstructure-tagged-pointer-map
- baseline_review_snapshot: a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1
- review_snapshot: 8991094fe6e36f754030d870c71f87c846983fc0e0f827e9c7213c2a2c07d49b
- 结论: passed

## 变更范围核对（相对 baseline manifest）

逐文件比对 `dev_sim snapshot --manifest`，相对 baseline 仅以下 3 个文件变化，无新增、无删除：

| 文件 | baseline sha256 | 当前 sha256 | 是否允许 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | e7e43718… | 允许（REQ-3/REQ-13 allowed_edit_paths） |
| mapstructure.go | f1cbf5a2… | 836d30b4… | 允许（仅 struct→map 路径 decodeMapFromStruct 及辅助函数） |
| mapstructure_test.go | 7816985a… | 2e6a1a2f… | 允许 |

其余 10 项（.github/workflows/test.yml、CHANGELOG.md、LICENSE、decode_hooks.go、decode_hooks_test.go、error.go、go.mod、mapstructure_benchmark_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go）sha256 与 baseline 完全一致。

## 逐项规则检查

- allowed_paths_only: passed — 仅 mapstructure.go / mapstructure_test.go / README.md。
- protected_paths_untouched: passed — go.mod、decode_hooks.go、error.go、三个 benchmark/bugs/examples 测试文件均未改动；go.mod 无变化、无新增依赖。
- reverse_decode_unchanged: passed — diff 只触及 decodeMapFromStruct（struct→map 路径）与新增辅助函数 structHasTag / structHasExportedField；decodeStructFromMap / decodePtr 等反向路径未改动。
- tag_name_from_config: passed — structHasTag(v.Elem().Type(), d.config.TagName) 读取配置，无写死默认 'mapstructure'。
- squash_nested_tagged_pointer: passed — squash 分支对指针解引用前补 !v.IsNil() 判空，容器内带标签指针经同一递归路径展开；容器其他字段仍展平。
- preserve_leaf_values: passed — 解引用仅在 !v.IsNil() 且 Elem 为含标签结构体时触发；*time.Time/*string/*int/无标签 *Basic 走 default 保留原样；reflect.Struct 分支对无导出字段叶结构（time.Time）保留原值不展开为空 map。
- nil_pointer_no_panic: passed — 普通 nil 指针走 default；squash nil 嵌入指针已判空不 panic。
- regression_discoverable: passed — 新增均为普通 TestXxx 函数，无构建标签/参数，go test -list 可见。
- no_skip_relax_external: passed — 无 t.Skip、无放松既有断言、无网络/外部服务，测试自包含。
- docs_only_change（本轮 REQ-13）: passed — 相对上一轮 CI（review_snapshot 583cdef7…）本轮仅 README.md 变化，mapstructure.go / mapstructure_test.go 内容未变（source/test 快照与 0004 一致）；README 示例与实现语义一致（无标签字段回退字段名、带标签非 nil 指针递归展开为嵌套 map、内部标签决定嵌套键）。

## 结论

通过。本轮用户可见说明（README.md）补充内容与实现一致、边界表述准确，且无越界改动。
