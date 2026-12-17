# 规则 Review 报告（rule_review / attempt 0001）

## 结论

**passed** — 当前候选变更严格限定在允许范围，无规则违规。

## 范围与基线

- 基线 review_snapshot：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`
- 当前 review_snapshot：`1d0025c06d21b71a3787f6d34f93f4aacfff7a13be12cca577644ce859db21f1`
- 当前 source_snapshot：`2c1a4d5dd9fdee8d803d7afb8b2a73c11dbdf540a6064a813d6df271e5730a6b`
- 基线 manifest 共 13 个文件；当前 manifest 仍为 13 个文件（无新增/删除）。

## 逐文件比对（manifest sha256）

| 文件 | 状态 |
| --- | --- |
| README.md | 变更（允许） |
| mapstructure.go | 变更（允许） |
| mapstructure_test.go | 变更（允许） |
| go.mod | 未变（无新依赖） |
| decode_hooks.go / decode_hooks_test.go | 未变 |
| error.go | 未变 |
| mapstructure_bugs_test.go / mapstructure_benchmark_test.go / mapstructure_examples_test.go | 未变 |
| CHANGELOG.md / LICENSE | 未变 |
| .github/workflows/test.yml | 未变 |

## 规则核验

1. **允许/禁止文件**：`git diff --name-only` 仅含 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个允许文件；无任何禁止文件被修改；无新增/删除文件（entry_count 13 → 13）。
2. **无新依赖**：`go.mod` 无 diff，仍为 `module github.com/mitchellh/mapstructure` + `go 1.14`，无 require。
3. **改动范围限定 struct→map 路径**：`mapstructure.go` 仅修改三处，全部围绕 `decodeMapFromStruct`：
   - `decodeMap`（struct→map 入口）调用点传 `expandPtrStruct=true`（line 802）；
   - `decodeMapFromStruct` 增加 `expandPtrStruct bool` 形参并在 `switch v.Kind()` 前对「非空指针到结构体」字段解引用（line 889 / 947-949）；
   - `decodeStruct`（struct→struct 中转，服务于反向解码）调用点传 `expandPtrStruct=false`（line 1234），保持反向行为不变。
   - 未触碰 `decodeStructFromMap`（map→struct 解码）等反向解码函数。
4. **不相关行为保持**：非结构体指针（`*string`/`*int`/`*[]string`）仍走 `default` 分支原值写入；nil 指针不满足 `!v.IsNil()` 条件，保持 default 原行为；squash/omitempty/remain 逻辑未被改动。

## 证据

- `diff.txt`：三个文件完整 diff（275 行）。
- `artifacts/dev-flow/worktree/baseline.json`：受控基线 manifest。
- `artifacts/dev-flow/implementations/source.json`：实现阶段已记录的源码/测试快照，与本阶段重算结果一致。
