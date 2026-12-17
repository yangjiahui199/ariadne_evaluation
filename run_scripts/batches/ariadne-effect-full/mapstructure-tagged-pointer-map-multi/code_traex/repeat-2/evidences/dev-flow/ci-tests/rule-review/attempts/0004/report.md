# Rule Review — attempt 0004

- 时间：2026-11-27T21:33:30Z
- 计划：rp-mapstructure-tagged-pointer-map
- 结论：passed

## 快照

- source_snapshot: `b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39`
- test_snapshot: `a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa`
- review_snapshot: `583cdef7efc1d23971ea97ece6b1e86087199643d6ea767e6e51b1fe88718444`
- baseline_review_snapshot: `a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`

以上三项均通过 `dev_sim snapshot`（CLI 0.2.9，`snapshot_supported=true`）按 `artifacts/dev-flow/worktree/scope.json` 实算得到，与 `implementations/implementation.json` 中记录的最终三项 ID 一致（source `b60fbd…`、test `a8c5184e…`、review `583cdef7…`）。上一轮 CI（attempt 0003）基于旧 test/review 快照（`c9a50f…`/`41ff06d…`）；本轮实现阶段新增了 `TestDecode_FromStructToMap_Regression`，故 test/review 快照已更新，需重新 review 与 UT。

## 变更范围核验

`git diff --name-only` 仅三个文件：`README.md`、`mapstructure.go`、`mapstructure_test.go`。

- `mapstructure.go` 变更仅落在 struct→map 路径：新增包级辅助函数 `structHasTag`、`structHasExportedField`；在 `decodeMapFromStruct` 中 (1) squash 分支解引用前补 `!v.IsNil()` 判空，(2) switch 之前对非 nil 且指向含标签结构体的指针字段执行 `v = v.Elem()`，(3) reflect.Struct 分支对无导出字段的叶结构（如 time.Time）在无 DecodeHook 时保留原值。反向解码路径 `decodeStructFromMap`、`decodePtr` 等均未改动。
- `mapstructure_test.go` 仅新增类型与测试用例（含新增 `TestDecode_FromStructToMap_Regression`），未修改既有用例。
- `README.md` 仅新增/扩展 “Struct to Map” 段落。

受保护路径（`go.mod`、`decode_hooks.go`、`error.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go`）均未改动；`go.mod` 无变化，无新增依赖。

## 规则核验

1. **allowed_paths_only**：通过。变更文件全部位于允许范围。
2. **protected_paths_untouched**：通过。`git diff --name-only` 无任何受保护路径。
3. **no_new_dependencies**：通过。`go.mod` 未变，无新增 require。
4. **reverse_decode_unchanged**：通过。diff 中不含 `decodeStructFromMap`/`decodePtr` 等 map→struct 反向路径改动。
5. **diff_valid**：通过。`changes.diff` 与工作区实际 `git diff` 一致。
6. **tag_name_from_config**：通过。`structHasTag(t reflect.Type, tagName string)` 与解引用处均传入 `d.config.TagName`，键名确定处 `tagValue := f.Tag.Get(d.config.TagName)` 为既有逻辑；新增逻辑无写死 `"mapstructure"` 字符串（默认值回退仅在 `NewDecoder` 既有代码）。
7. **squash_nested_tagged_pointer**：通过。squash 嵌入容器经同一 `decodeMapFromStruct` 递归解码，容器内部非 nil 带标签指针字段命中解引用分支展开为嵌套 map，容器字段键仍展平到外层 map。
8. **preserve_leaf_values**：通过。解引用仅在 `!v.IsNil() && Elem.Kind()==Struct && structHasTag(...)` 时发生，故 `*time.Time`/标量指针/无标签叶结构指针均走 default 分支保留原指针；`time.Time` 值（无导出字段）在 reflect.Struct 分支被保留为叶值而非展开为空 map。
9. **nil_pointer_no_panic**：通过。squash 分支解引用前已补 `!v.IsNil()` 判空；普通 nil 指针字段命中 `!v.IsNil()` 短路不展开。
10. **regression_discoverable**：通过。`TestDecode_FromStructToMap_Regression` 为普通 TestXxx 函数、无构建标签/参数，`go test -list 'TestDecode_FromStructToMap_Regression' ./...` 可见并可被 `go test -count=1 ./...` 运行。
11. **no_skip_relax_external**：通过。测试文件中无 `t.Skip`/`.Skip(`，既有断言未放松，无网络/外部服务调用（无 `http.`、`net/`、`os/exec`、`Dial` 等引用）。

## 结论

当前候选变更符合允许范围、受保护路径与任务规则，无违规；review 通过。
