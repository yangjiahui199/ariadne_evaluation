# rule_review — 自动化回归轮次（attempt 0006）

- 时间：2026-11-27T21:12:30Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 快照与基线

- 当前 review_snapshot：`a76e885ab9a7e058d922fa8c1e75005c3c7ffca7a620b50a7d0ba1f088de6811`（2026-11-27T21:11:51Z 用 `dev_sim snapshot . --exclude artifacts --exclude .trae --exclude .claude --exclude .codex --exclude .code_flow --exclude .dev_sim_data --manifest --json` 实测，entry_count=13，与 implementations/implementation.json 记录的 review_snapshot 一致）。
- 基线 review_snapshot：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`（worktree/baseline.json）。

## 差异核对（manifest 逐文件比对）

基线 13 项 → 当前 13 项，无新增、无删除文件。仅 3 个文件内容变化：

| 文件 | 基线 sha256 | 当前 sha256 | 结论 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | 8cb62c18… | 内容变化（允许范围） |
| mapstructure.go | f1cbf5a2… | 5376cddf… | 内容变化（允许范围） |
| mapstructure_test.go | 7816985a… | 430ee4c8… | 内容变化（允许范围） |

其余 10 个文件（.github/workflows/test.yml、CHANGELOG.md、LICENSE、decode_hooks.go、decode_hooks_test.go、error.go、go.mod、mapstructure_benchmark_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go）sha256 与基线完全一致。

## 规则检查

- 允许范围：改动仅涉及 README.md、mapstructure.go、mapstructure_test.go，全部在允许范围内。
- `go.mod` sha256 未变（d12bdf09…），未引入新依赖；无 go.sum 变更。
- `mapstructure.go` 的 diff 仅触及 `decodeMapFromStruct`（struct→map 路径）：在 switch 前新增对 `v.Kind()==reflect.Ptr && !v.IsNil() && v.Elem().Kind()==reflect.Struct && d.structHasTag(v.Elem().Type())` 的解引用，并新增只读辅助函数 `structHasTag`（按 `d.config.TagName` 判定类型是否含配置标签）。未触碰反向解码（map→struct）逻辑。
- 本轮 task#6：mapstructure.go 与 README.md 无本轮新增行为变化（既已满足边界）；仅 mapstructure_test.go 新增可由 `go test -count=1 ./...` 发现并运行的单一回归测试 `TestDecode_TaggedPointerStructToMap_Regression`（子测试 NestedTags / SquashValueEmbedded / SquashPointerEmbedded / ExplicitTagName / NilAndTimeLeafValues），覆盖嵌套标签、squash、显式 TagName、nil/时间叶值四类场景。
- 回归测试未 t.Skip、未删除既有用例、未放松断言、未使用真实外部服务（diff 中无 http/net/dial/localhost/127.0.0.1/os.Getenv/exec 等外部服务调用）。
- gofmt：`gofmt -l` 对 mapstructure.go 报出差异，但该差异全部位于文件头部包级文档注释（Go 新版 gofmt 将旧式文档注释重排为 `#` 标题 + tab 缩进代码块），属于基线既有的文档注释风格差异，不在本轮 diff 内；本轮实际变更行（decodeMapFromStruct 解引用 + structHasTag）gofmt 干净。mapstructure_test.go / decode_hooks.go / error.go gofmt 干净。`go vet ./...` 退出码 0。

## 结论

真实差异检查无违规：3 个允许文件内容变化、无新增/删除文件、无依赖变更、反向解码规则未触碰、回归测试不跳过/删除旧用例、不放松断言、不使用真实外部服务；rule_review 门禁 passed。
