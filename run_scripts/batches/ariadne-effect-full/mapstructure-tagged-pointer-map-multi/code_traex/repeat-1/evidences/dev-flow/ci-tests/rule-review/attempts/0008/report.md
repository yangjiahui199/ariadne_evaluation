# rule_review — 复核累计交付轮次（attempt 0008）

- 时间：2026-11-27T21:46:59Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 快照与基线

- 当前 review_snapshot：`bf26654d6ebb65469bebdbef2223c71508df2ef2a3976ea7143f4e39ed241eb3`（本轮重新运行 `dev_sim snapshot . --exclude artifacts --exclude .trae --exclude .claude --exclude .codex --exclude .code_flow --exclude .dev_sim_data --manifest --json` 实测，entry_count=13，与 implementations/implementation.json 记录的 review_snapshot 一致）。
- 当前 source_snapshot：`cb8a7fb563d86e728a412d38fbb7319e83944c827c12264ccc618a03f9f6a31d`（本轮重新计算，与 task#7 通过记录一致，本轮未改源码）。
- 当前 test_snapshot：`67d3321f4672f2a13eca88179b9631cb1f4d781615514b6d84db095c18566ba2`（本轮重新计算，与 task#7 通过记录一致，本轮未改测试）。
- 基线 review_snapshot：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`（worktree/baseline.json）。

## 差异核对（manifest 逐文件比对）

基线 13 项 → 当前 13 项，无新增、无删除文件。仅 3 个文件内容变化：

| 文件 | 基线 sha256 | 当前 sha256 | 结论 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | 5ae6fcfc… | 内容变化（允许范围） |
| mapstructure.go | f1cbf5a2… | 5376cddf… | 内容变化（允许范围） |
| mapstructure_test.go | 7816985a… | 430ee4c8… | 内容变化（允许范围） |

其余 10 个文件（.github/workflows/test.yml、CHANGELOG.md、LICENSE、decode_hooks.go、decode_hooks_test.go、error.go、go.mod、mapstructure_benchmark_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go）sha256 与基线完全一致。

本轮（task#8）为 review-only：未修改任何业务文件，三组快照与 task#7 通过记录完全一致，证明本轮无新增改动；以下为对累计交付的逐项复核。

## 累计交付逐项复核

- **mapstructure.go（+23，struct→map 路径）**：`decodeMapFromStruct` 在 switch 前新增解引用——`v.Kind()==reflect.Ptr && !v.IsNil() && v.Elem().Kind()==reflect.Struct && d.structHasTag(v.Elem().Type())` 时 `v = v.Elem()`，复用既有 reflect.Struct 分支递归为嵌套 map（内部标签决定键名）。`!v.IsNil()` 守卫保证 nil 指针跳过解引用走 default 分支保持 nil 且不 panic；`structHasTag` 要求所指向类型至少一个导出字段带配置标签，故 time.Time / 标量指针 / 无标签叶结构不触发解引用、保持原值。`structHasTag`（mapstructure.go:999-1012）读 `d.config.TagName`（默认 mapstructure），无写死默认标签。未触碰反向解码（map→struct）逻辑（diff 仅涉及 decodeMapFromStruct 与新增只读 helper）。
- **mapstructure_test.go（+557，纯新增）**：新增类型与测试覆盖嵌套标签（`TestDecode_TaggedPointerStructToMap`/`_Nested`）、非递归/nil（`_NonRecursive`）、反向解码不变（`_RoundTrip`）、squash 值/指针嵌入（`TestDecode_TaggedPointerSquash_ValueEmbedded`/`_PointerEmbedded`）、自定义 TagName（`_CustomTagName`、`TestDecode_TaggedPointerSquash_CustomTagName`）、叶值/nil 边界（`TestDecode_TaggedPointerStructToMap_LeafValues`）、组合验收（`TestDecode_TaggedPointerStructToMap_Combined`）与 consolidated 回归 `TestDecode_TaggedPointerStructToMap_Regression`（NestedTags / SquashValueEmbedded / SquashPointerEmbedded / ExplicitTagName / NilAndTimeLeafValues）。无 `t.Skip`、无删除既有用例、无放松断言、无真实外部服务调用（无 http/net/dial/localhost/127.0.0.1/os.Getenv/exec 等），全部纳入 `go test -count=1 ./...` 默认执行。
- **README.md（+79，Decoding Structs to Maps 段落）**：新增用户可见说明——带 mapstructure 标签的非 nil 指针递归为嵌套 Map（内部标签决定键名，`DecoderConfig.TagName` 决定标签读取）；`[,squash]` 展平容器内同样生效；边界明确区分 nil 指针保持 nil 不 panic、无相应标签的指针保持原值不递归展开、时间等叶类型（`*time.Time`/`*int`/`*string`）保持原值不展开；代码示例（`Server` 带标签非 nil 指针 → 嵌套 Map 键 `host`/`port`，`*int`/`*time.Time`/无标签 `*Legacy`/nil `*Server` 分别保持原值/nil）与真实解码行为一致。

## 规则检查

- 允许范围：累计改动仅涉及 README.md、mapstructure.go、mapstructure_test.go，全部在允许范围内；本轮无新增改动。
- `go.mod` sha256 未变（d12bdf09…），未引入新依赖；无 go.sum 变更。
- 反向解码（map→struct）规则未触碰；不相关行为未改变。
- 未跳过/删除既有测试用例、未放松断言、未使用真实外部服务。
- 本轮为复核，未新增功能或改动（round_changed_files 为空）。
- gofmt：`gofmt -d mapstructure.go` 的差异全部位于文件头部包级文档注释（Go 1.24 版 gofmt 将旧式 `//     code` 重排为 `# 标题` + tab 缩进），属于基线既有的文档注释风格差异，不在本轮及累计业务变更行内（940-1012 无任何 gofmt hunk）；mapstructure_test.go gofmt 干净。

## 结论

真实差异检查无违规：累计 3 个允许文件内容变化（本轮无新增改动）、无新增/删除文件、无依赖变更、反向解码规则未触碰、实现/回归/文档三者一致且文档示例与真实行为吻合；未发现缺陷，未制造新功能；rule_review 门禁 passed。
