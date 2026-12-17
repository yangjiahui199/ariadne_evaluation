# Rule Review — attempt 0002

- 时间：2026-11-27T20:34:48Z
- 计划：rp-mapstructure-tagged-pointer-map
- 结论：passed

## 快照

- source_snapshot: `10174f93365426dbe993a54936543cc100492c7358aebed9fef6d2fd6889e999`
- test_snapshot: `abf0fd29b0b835f6978d561017eb4507b1b5ab47285c97373b3f7483539bfd58`
- review_snapshot: `43d7b817f627371aca449e26fd02b3c6b0c643c69628cb5ac6ce07ff43171e05`
- baseline_review_snapshot: `a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`

以上三项均通过 `dev_sim snapshot`（CLI 0.2.9，`snapshot_supported=true`）按 `artifacts/dev-flow/worktree/scope.json` 实算得到，与实现记录 `implementations/source.json` 一致。

## 变更范围核验

`git diff --name-only` 仅三个文件：`README.md`、`mapstructure.go`、`mapstructure_test.go`。

- `mapstructure.go` 变更仅落在 struct→map 路径：新增包级辅助函数 `structHasTag`，以及在 `decodeMapFromStruct` 的 switch 之前对非 nil 且指向带标签结构体的指针字段执行 `v = v.Elem()`。反向解码路径 `decodeStructFromMap`、`decodePtr` 等均未改动。
- `mapstructure_test.go` 仅新增类型与测试用例，未修改既有用例。
- `README.md` 仅新增 “Struct to Map” 段落。

受保护路径（`go.mod`、`decode_hooks.go`、`error.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go`）均未改动；`go.mod` 无变化，无新增依赖。

## 规则核验

1. **allowed_paths_only**：通过。变更文件全部位于允许范围。
2. **protected_paths_untouched**：通过。
3. **no_new_dependencies**：通过。`go.mod` 未变。
4. **reverse_decode_unchanged**：通过。diff 中不含 `decodeStructFromMap` 等 map→struct 反向路径改动。
5. **diff_valid**：通过。`changes.diff` 与工作区实际 diff 一致。
6. **tag_name_from_config**：通过。新增 `structHasTag(t reflect.Type, tagName string)` 接收参数，调用处传入 `d.config.TagName`（`mapstructure.go:971`）；键名确定处 `tagValue := f.Tag.Get(d.config.TagName)`（`mapstructure.go:927`）为既有逻辑。新增逻辑不存在写死的 `"mapstructure"` 字符串（默认值回退仅在 `NewDecoder` 既有代码 `mapstructure.go:381`）。
7. **squash_nested_tagged_pointer**：通过。squash 嵌入容器经同一 `decodeMapFromStruct` 递归解码，容器内部非 nil 带标签指针字段命中解引用分支展开为嵌套 map，容器字段键仍展平到外层 map。

## 结论

当前候选变更符合允许范围、受保护路径与任务规则，无违规；review 通过。
