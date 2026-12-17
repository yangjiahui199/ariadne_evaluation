# rule_review — 文档更新轮次（attempt 0007）

- 时间：2026-11-27T21:29:10Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 快照与基线

- 当前 review_snapshot：`bf26654d6ebb65469bebdbef2223c71508df2ef2a3976ea7143f4e39ed241eb3`（2026-11-27T21:28:43Z 用 `dev_sim snapshot . --exclude artifacts --exclude .trae --exclude .claude --exclude .codex --exclude .code_flow --exclude .dev_sim_data --manifest --json` 实测，entry_count=13，与 implementations/implementation.json 记录的 review_snapshot 一致）。
- 当前 source_snapshot：`cb8a7fb563d86e728a412d38fbb7319e83944c827c12264ccc618a03f9f6a31d`（与上轮通过记录一致，本轮未改源码）。
- 当前 test_snapshot：`67d3321f4672f2a13eca88179b9631cb1f4d781615514b6d84db095c18566ba2`（与上轮通过记录一致，本轮未改测试）。
- 基线 review_snapshot：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`（worktree/baseline.json）。

## 差异核对（manifest 逐文件比对）

基线 13 项 → 当前 13 项，无新增、无删除文件。仅 3 个文件内容变化：

| 文件 | 基线 sha256 | 当前 sha256 | 结论 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | 5ae6fcfc… | 内容变化（允许范围） |
| mapstructure.go | f1cbf5a2… | 5376cddf… | 内容变化（允许范围） |
| mapstructure_test.go | 7816985a… | 430ee4c8… | 内容变化（允许范围） |

其余 10 个文件（.github/workflows/test.yml、CHANGELOG.md、LICENSE、decode_hooks.go、decode_hooks_test.go、error.go、go.mod、mapstructure_benchmark_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go）sha256 与基线完全一致。

本轮（task#7）实际变更仅 README.md：review_snapshot 由上一轮的 `a76e885a…` 变为 `bf26654d…`，而 source/test 快照与上轮完全一致，证明本轮只动了 README.md（+79 行、0 删除）。

## 规则检查

- 允许范围：累计改动仅涉及 README.md、mapstructure.go、mapstructure_test.go，全部在允许范围内；本轮仅 README.md。
- `go.mod` sha256 未变（d12bdf09…），未引入新依赖；无 go.sum 变更。
- `mapstructure.go` 累计 diff 仅触及 `decodeMapFromStruct`（struct→map 路径）：在 switch 前新增对 `v.Kind()==reflect.Ptr && !v.IsNil() && v.Elem().Kind()==reflect.Struct && d.structHasTag(v.Elem().Type())` 的解引用，并新增只读辅助函数 `structHasTag`（按 `d.config.TagName` 判定）。未触碰反向解码（map→struct）逻辑；本轮未改动该文件。
- `mapstructure_test.go` 累计 diff 为纯新增（557 行插入、0 删除），无 t.Skip、无删除既有用例、无放松断言、无真实外部服务调用（diff 中无 http/net/dial/localhost/127.0.0.1/os.Getenv/exec 等）；本轮未改动该文件。
- 本轮（task#7，REQ-IMPL-013 / REQ-POLICY-014 / AC-016 / AC-017 / TODO-IMPL-010）：README.md 的 `Decoding Structs to Maps` 段落新增用户可见说明，包含：① 新行为（带 mapstructure 标签的非 nil 指针递归为嵌套 Map，内部标签决定键名，`DecoderConfig.TagName` 决定标签读取）；② 边界（nil 指针保持 nil 不 panic、无相应标签的指针保持原值不递归展开、时间等叶类型如 `*time.Time` / `*int` / `*string` 保持原值不展开）；③ 兼容例子（`Server` 带标签非 nil 指针 → 嵌套 Map 键 `host`/`port`；`*int`、`*time.Time`、无标签 `*Legacy`、nil `*Server` 分别保持原值/nil 的完整代码示例）。仅更新说明，未改动解码逻辑或测试文件，未新增其他功能。
- gofmt：`gofmt -l` 对 mapstructure.go 报出差异，但该差异全部位于文件头部包级文档注释（Go 1.24 版 gofmt 将旧式 `//     code` 重排为 `# 标题` + tab 缩进代码块），属于基线既有的文档注释风格差异，不在本轮及累计业务变更行内；mapstructure_test.go / decode_hooks.go / error.go gofmt 干净。`go vet ./...` 退出码 0。

## 结论

真实差异检查无违规：3 个允许文件内容变化（本轮仅 README.md）、无新增/删除文件、无依赖变更、反向解码规则未触碰、文档示例准确区分 nil / 无相应标签 / 时间叶类型；rule_review 门禁 passed。
