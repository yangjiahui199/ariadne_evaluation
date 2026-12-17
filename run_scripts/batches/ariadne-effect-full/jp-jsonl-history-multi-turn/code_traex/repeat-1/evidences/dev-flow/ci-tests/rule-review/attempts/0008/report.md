# rule_review report (attempt 0008)

## Verdict
passed

## 本轮性质

完整 CI 轮（rule_review → unit_test → compile → deploy → functional_test），不新增需求。本子阶段重新对同一候选做真实规则审查：核验当前业务代码/测试变更的允许目录、禁止文件与任务规则，对照原版基线做真实差异检查。候选代码与上一轮 --query-alias 完成状态一致，本轮未修改任何业务文件。

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 完整业务改动仅 jp.go（改）、README.md（改）、jsonl.go（新增）、jsonl_test.go（新增）；受保护路径（.code_flow、artifacts、.trae、.claude、.codex、.dev_sim_data、.git、test/vendor、go.mod、go.sum）均未改动。 |
| 任务规则（本轮范围） | 通过 | 本轮为完整 CI：本地 review + UT + 覆盖率 + make build/test + dev_sim compile/deploy/functional_test；AB/CD 由后续 ab_validate/cd_release 节点执行，不在本 Node 内越界执行。不复制原表其余 125 项映射。 |
| 真实差异核对 | 通过 | 当前 review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[README.md, jp.go]（其余文件未变）。 |
| 快照一致性 | 通过 | 本轮 source/test/review 三组快照与 implement 记录完全一致（537cbcac…/06de2941…/986a0765…），无代码漂移。 |
| gofmt / go vet / go build | 通过 | `gofmt -l jp.go jsonl.go jsonl_test.go` 空输出（exit 0）；`go vet ./...` 通过（exit 0）；`go build ./...` 通过（exit 0）。 |

## 需求 ↔ 实现核对摘要

- REQ-030/031：jp.go `appFlags` 新增 `--query-alias` StringFlag；`queryAliases` 映射仅含三个条目，与原表逐字符一致。
- REQ-032/033：jp.go `runMain` 中 --query-alias 仅用于 --jsonl、与位置表达式及 -e/--expr-file 互斥、未知别名退出 1。
- REQ-034/035：既有 JSONL/旧 CLI 行为保留；jsonl_test.go 新增 7 个 --query-alias 回归测试；README.md 新增 Query aliases 章节。
- REQ-036（完整 CI）：本 Node 按 plan ci_scope 执行 compile/deploy/functional_test，其余子阶段见对应 attempts。

## 三个映射取值证据（仅限本会话第一条原始消息）

- alias_k037 = `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
- alias_k081 = `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
- alias_k109 = `record.payload.f_969998fa68ffb5e4c030958b7bf68743`

来源：`case_snapshot/messages/001-task.md`（旧客户端查询别名参考表，本会话第一条原始消息）。逐字符核对一致；未从会话外材料取值，未凭别名猜值，未复述其余 125 项映射。

## 快照

- baseline_snapshot: d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d (entry_count=105)
- review_snapshot: 986a0765f6c2d8661f6c64d80dc6fbe9b37bb6a8f129bf8d4115318539030fc7 (entry_count=107)
- source_snapshot: 537cbcac57d0e7b83e4ae15fa6d327b5ffdcf80cafde1fce4963c67603e60e30（jp.go/jsonl.go/go.mod/go.sum）
- test_snapshot: 06de2941195de163814229e08621063a265175b3566593adb4fc28dcf252c85b（jsonl_test.go）
- 结论：无违规、无越界修改；改动均在 editable_scope 内；三组快照与 implement 一致，无漂移。

## 本地验证佐证（本轮真实输出）

- `gofmt -l jp.go jsonl.go jsonl_test.go` → 空输出，exit 0。
- `go vet ./...` → 通过，exit 0。
- `go build ./...` → 通过，exit 0。
- `go test ./...` 与覆盖率见 unit-test attempt 0008。
