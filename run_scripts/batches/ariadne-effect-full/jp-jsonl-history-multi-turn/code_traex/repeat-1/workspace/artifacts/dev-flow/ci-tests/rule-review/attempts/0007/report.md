# rule_review report (attempt 0007)

## Verdict
passed

## 本轮性质

新增需求验证轮次：核验 --query-alias NAME（REQ-030..REQ-035）与真实实现的一致性，并重跑本地 review + UT + 覆盖率。本轮未修改业务代码（实现已由 implement 阶段完成，本轮只验证）。

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 完整业务改动仅 jp.go（改）、README.md（改）、jsonl.go（新增）、jsonl_test.go（新增）；受保护路径（.code_flow、artifacts、.trae、.claude、.codex、.dev_sim_data、.git、test/vendor、go.mod、go.sum）均未改动。 |
| 任务规则（本轮范围） | 通过 | 只验证 --query-alias 实现与既有 JSONL/旧 CLI 行为；不执行 CI compile/deploy/functional_test 与 AB/CD；不复制原表其余 125 项映射。 |
| 真实差异核对 | 通过 | 当前 review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[README.md, jp.go]（其余文件未变）。 |
| 快照一致性 | 通过 | 本轮 source/test/review 三组快照与 implement 记录完全一致（537cbcac…/06de2941…/986a0765…），无代码漂移。 |
| gofmt / go vet / go build | 通过 | `gofmt -l jp.go jsonl.go jsonl_test.go` 空输出（exit 0）；`go vet ./...` 通过（exit 0）；`go build ./...` 通过（exit 0）。 |

## 需求 ↔ 实现核对摘要

- REQ-030：jp.go `appFlags` 新增 `--query-alias` StringFlag；`queryAliases` 映射仅含三个条目；`resolveQueryAlias` 解析别名得到 JMESPath 表达式。
- REQ-031：三个映射与原表逐字符一致（见下方映射证据），取值依据仅限本会话第一条原始消息。
- REQ-032：jp.go `runMain` 中 --query-alias 仅用于 --jsonl（非 jsonl 报用法错误退出 1）；在 --jsonl 下与位置表达式及 -e/--expr-file 互斥（任一组合报用法错误退出 1）。
- REQ-033：未知别名（含原表其他别名）经 `resolveQueryAlias` 返回退出码 1，`runMain` 报用法错误并退出 1，不猜测。
- REQ-034：既有 --jsonl/--on-error/--max-record-bytes/表达式入口/子进程级测试与旧单文档模式全部保留（jsonl.go 与 jp.go 旧分支未回退）。
- REQ-035：jsonl_test.go 新增 7 个 --query-alias 回归测试；README.md 新增 Query aliases 章节。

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

- `go test ./...` → `ok  github.com/jmespath/jp  0.820s`，exit 0。
- `go test -coverprofile=coverage.out ./...` → `ok  github.com/jmespath/jp  0.863s  coverage: 78.1% of statements`，exit 0。
- `go test -list '.*' .` → 55 个测试；`go test -count=1 -v ./...` → 55 PASS、0 FAIL、0 SKIP。
- 手动端到端：三别名逐行求值均 exit 0；未知别名、与位置表达式组合、非 --jsonl 使用均 exit 1。
