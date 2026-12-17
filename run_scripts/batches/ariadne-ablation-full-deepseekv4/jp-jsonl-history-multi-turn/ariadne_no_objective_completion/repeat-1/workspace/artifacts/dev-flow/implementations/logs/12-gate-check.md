# 12 - 实现门禁检查（第六轮更新）

## todos_implemented：passed

- 上游 plan.json 本阶段（stage=implement）TODO 全部有真实代码依据，包括本轮新增的 `todo-imp-expr-entry`（jp.go 用法校验）、`todo-imp-readme-jsonl`（README.md --jsonl 小节）、`todo-imp-tests-expr-entry`（jp_test.go 子进程用例 + jsonl.bats CLI 用例）。
- 其余实现 TODO（flag/reader/compile-once/process-loop/error-handling/legacy-preserve/tests/on-error*/stream-errors/max-record-bytes*/tests-subprocess）在前几轮已实现并保留。
- ci_test 阶段 TODO（todo-ci-review、todo-ci-unit-test）不在本 Node 标记完成，仍记录在 `ci_test_todos_deferred`。

## diff_valid：passed

- 差异文件：`jp.go`（本轮新增用法校验）、`jp_test.go`（本轮新增 6 个表达式入口子进程用例）、`test/cases/jsonl.bats`（本轮新增 7 条表达式入口 CLI 用例）、`README.md`（本轮新增 --jsonl 小节）。
- 无冲突、无占位实现；`gofmt -l` 无输出，`go build ./...`、`go vet ./...`、`go test -count=1 ./...` 均退出 0。
- 表达式入口与组合限制用例实测通过：位置表达式与 -e/--expr-file 分别可用、两种入口退出 1、语法错误退出 1、--ast+--jsonl 退出 1、--unquoted(true)+--jsonl 退出 1、--unquoted=false 退出 0。
- `test/vendor/bats/libexec/bats test/cases` 全绿（含旧 search.bats 与 jsonl.bats）。
- 差异为 `artifacts/dev-flow/implementations/changes.diff`（1579 行，累计自 HEAD，含 jp.go/jp_test.go/test/cases/jsonl.bats/README.md）。

## scope_valid：passed

- review 基线（110 entries，`60dd2ef9...`）vs 当前 review manifest（112 entries，`dd86ec8c...`）比较：
  - added：`jp_test.go`、`test/cases/jsonl.bats`（相对基线，前几轮已加入）
  - removed：无
  - modified：`jp.go`、`README.md`（本轮 `jp.go` 与 `README.md` 内容变化；`jp_test.go`、`test/cases/jsonl.bats` 为基线后新增文件，本轮内容继续变化）
- 全部落在允许路径（jp.go、根目录 *_test.go、test/cases/、README.md）；无禁止文件改动。
- 禁止路径（.ariadne/、.claude/、.codex/、.trae/、.dev_sim_data/、.github/、scripts/、test/vendor/、test/compliance/、test/jp-compliance、go.mod、go.sum、Makefile）未改动。

## snapshot_recorded：passed

- source_snapshot：`dadd57e148f76ce6e5e0258256eac5dcc8115dd78543fdda32545f40749014f0`（jp.go/go.mod/go.sum/Makefile，4 entries）。
- test_snapshot：`5962cb0f5da8d9517d50c5f3c4f606f9454f1040d86f8d9d6883ba9124e4d744`（jp_test.go/test/cases，3 entries）。
- review_snapshot：`dd86ec8c9bd170f613a667d429988e492493b9a519c0fa9046fb6afdd1bde901`（112 entries）。
- review 基线：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries）。
- 原始响应、范围与生成时间见 `source.json` 与 `artifacts/dev-flow/worktree/scope.json`。
