# Rule Review — attempt 0007

- plan_id: rp-mapstructure-tagged-pointer-map
- generated_at: 2026-11-27T22:24:43Z
- baseline_review_snapshot: a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1
- review_snapshot: 8991094fe6e36f754030d870c71f87c846983fc0e0f827e9c7213c2a2c07d49b
- source_snapshot: b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39
- test_snapshot: a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa

## 结论

passed。本轮候选相对原始基线仅 README.md / mapstructure.go / mapstructure_test.go 三个允许文件变化，无新增/删除文件，受保护路径未改动，无新增依赖，反向解码路径未改动。

## 差异核对（相对 baseline manifest）

- 变化文件（sha256 与基线不同）：README.md、mapstructure.go、mapstructure_test.go —— 均在 allowed_edit_paths 内。
- 未变化（与基线一致）：.github/workflows/test.yml、CHANGELOG.md、LICENSE、decode_hooks.go、decode_hooks_test.go、error.go、go.mod、mapstructure_benchmark_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go。
- entry_count 基线 13 = 当前 13，无文件新增或删除。

## 规则逐项核验

1. allowed_paths_only：git diff --name-only 仅 README.md、mapstructure.go、mapstructure_test.go，全部允许。passed
2. protected_paths_untouched：go.mod、decode_hooks.go、error.go 及三个 benchmark/bugs/examples 测试文件 sha256 与基线一致，未改动。passed
3. no_new_dependencies：go.mod 未变，无新增依赖。passed
4. reverse_decode_unchanged：diff 仅触及 decodeMapFromStruct 与新增辅助函数 structHasTag/structHasExportedField（struct→map 路径），未触及 decodeStructFromMap/decodePtr。passed
5. diff_valid：changes.diff 可正常解析，改动集中且语义一致。passed
6. tag_name_from_config：新增 structHasTag 与解引用处读取 d.config.TagName，无写死默认 'mapstructure'。passed
7. squash_nested_tagged_pointer：squash 分支内带标签指针仍走同一 decodeMapFromStruct 递归展开。passed
8. preserve_leaf_values：解引用仅在 structHasTag 为真时触发，*time.Time/*string/*int/无标签叶结构指针保持原样；无导出字段叶结构（time.Time）走 SetMapIndex 保留原值。passed
9. nil_pointer_no_panic：squash 分支解引用前补 !v.IsNil() 判空，普通 nil 指针走 default 分支不展开。passed
10. regression_discoverable：回归用例为普通 TestXxx 函数，go test -list 可见，无构建标签或额外参数。passed
11. no_skip_relax_external：无 t.Skip 跳过旧用例、无放松既有断言、无网络/外部服务调用。passed
12. docs_consistent：README 示例与实现语义一致。passed
13. no_source_change_this_round：本轮（REQ-15）要求不新增功能或改动受评源码/测试/文档；source/test/review 快照与实现记录（b60fbd5f…/a8c5184e…/8991094f…）完全一致，证明本轮未改任何业务文件。passed
