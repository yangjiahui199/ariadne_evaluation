# 规则 Review 报告（rule_review / attempt 0002）

## 结论

**passed** — 当前候选变更（README.md、mapstructure.go、mapstructure_test.go）严格限定在允许范围，无新依赖，反向（map→struct）解码规则未改变。

## 范围与基线

- 基线 review_snapshot：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`（worktree/baseline.json，13 文件）
- 当前 review_snapshot：`7e3072a78299a6caa2a42b4dc8a6a309efb0da858f8d79fed5c202c7ef34b681`（本次重算，13 文件）
- 当前 source_snapshot：`2c1a4d5dd9fdee8d803d7afb8b2a73c11dbdf540a6064a813d6df271e5730a6b`
- 当前 test_snapshot：`032b2781b5d220752c8bbfa7f985292d7c04b7759880eaa8987b5ac61c3a0b76`
- 快照生成时间：`2026-12-05T16:06:41Z`

## 逐文件比对（manifest sha256，对比 baseline）

| 文件 | 状态 |
| --- | --- |
| README.md | 变更（允许） |
| mapstructure.go | 变更（允许） |
| mapstructure_test.go | 变更（允许） |
| go.mod | 未变（无新依赖） |
| decode_hooks.go / decode_hooks_test.go | 未变 |
| error.go | 未变 |
| mapstructure_bugs_test.go / mapstructure_benchmark_test.go / mapstructure_examples_test.go | 未变 |
| CHANGELOG.md / LICENSE / .github/workflows/test.yml | 未变 |

`git diff --name-only` 仅含 README.md、mapstructure.go、mapstructure_test.go 三个允许文件；review manifest entry_count 13 → 13，无新增/删除文件。

## 规则核验

1. **允许/禁止文件**：仅三个允许文件被修改；`go.mod`、`decode_hooks.go`、`error.go` 等禁止文件均无 diff；无新增/删除文件。
2. **无新依赖**：`git diff -- go.mod` 为空；`go.mod` manifest sha256 与基线一致（`d12bdf09…`），仍为 `module github.com/mitchellh/mapstructure` + `go 1.14`，无 require。
3. **改动范围限定 struct→map 路径**：`mapstructure.go` 仅四处修改，全部围绕 `decodeMapFromStruct`：
   - `decodeMap`（struct→map 入口）调用点传 `expandPtrStruct=true`（line 802），仅影响 struct→map 导出路径；
   - `decodeMapFromStruct` 增加 `expandPtrStruct bool` 形参（line 889），并在 `switch v.Kind()` 前对「非 nil 指针到结构体」字段解引用（line 947-949），使其走 `case reflect.Struct` 展开分支，递归展开为嵌套 map（内部键名由内部字段 tag 决定，无 tag 用字段名）；
   - `decodeStruct`（struct→struct 中转，服务于反向/结构体互转）调用点传 `expandPtrStruct=false`（line 1234），保持该路径行为与改动前一致。
   - **未触碰** `decodeStructFromMap`（map→struct 反向解码函数）：`git diff -- mapstructure.go | grep decodeStructFromMap` 为空。
4. **不相关行为保持**：非结构体指针（`*string`/`*int`/`*[]string`/`*map` 等）仍走 `default` 分支原值写入；nil 指针不满足 `!v.IsNil()` 条件，保持 default 原行为；`squash`/`omitempty`/`remain` 逻辑未被改动。
5. **README 一致性**：新增 `Decoding Structs to Maps` 小节，描述非 nil 指向结构体指针被解引用展开为嵌套 map，外层键为字段名或 `mapstructure` tag 名，嵌套 map 键由内部字段 tag 决定；与实现一致。

## 证据

- `diff.txt`：三个文件完整 diff（321 行）。
- `artifacts/dev-flow/worktree/baseline.json`：受控基线 manifest（13 文件）。
- `artifacts/dev-flow/implementations/source.json`：实现阶段记录的源码/测试/审查快照，与本阶段重算结果一致。
