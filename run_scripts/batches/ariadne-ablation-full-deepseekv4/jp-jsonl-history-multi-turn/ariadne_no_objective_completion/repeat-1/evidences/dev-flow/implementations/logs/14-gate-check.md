# 14 - 实现门禁检查（第七轮更新）

## todos_implemented：passed

- 上游 plan.json 本阶段（stage=implement）TODO 全部有真实代码依据，包括本轮新增的 `todo-imp-query-alias`（jp.go 映射表与用法校验）、`todo-imp-query-alias-doc`（README.md --jsonl 小节）、`todo-imp-tests-query-alias`（jp_test.go + jsonl.bats 用例）。
- 其余实现 TODO（flag/reader/compile-once/process-loop/error-handling/legacy-preserve/tests/on-error*/stream-errors/max-record-bytes*/tests-subprocess/expr-entry/readme-jsonl/tests-expr-entry）在前几轮已实现并保留。
- ci_test 阶段 TODO（todo-ci-review、todo-ci-unit-test）不在本 Node 标记完成，仍记录在 `ci_test_todos_deferred`。

## diff_valid：passed

- 差异文件：`jp.go`（--query-alias flag/映射/校验）、`jp_test.go`（TestQueryAliasMap + 4 个子进程用例）、`test/cases/jsonl.bats`（6 条 CLI 用例）、`README.md`（--query-alias 说明）。
- 无冲突、无占位实现；`gofmt -l` 无输出，`go build ./...`、`go vet ./...`、`go test ./...` 均退出 0。
- 三个别名实测输出与直接表达式逐字节一致；未知别名/互斥/旧模式均退出 1。
- `test/vendor/bats/libexec/bats test/cases` 全绿（含旧 search.bats 与 jsonl.bats）。
- 差异为 `artifacts/dev-flow/implementations/changes.diff`（1764 行，累计自 HEAD，含 jp.go/jp_test.go/test/cases/jsonl.bats/README.md）。

## scope_valid：passed

- review 基线（110 entries，`60dd2ef9...`）vs 当前 review manifest（112 entries，`0745c90e...`）比较：
  - added：`jp_test.go`、`test/cases/jsonl.bats`（相对基线，前几轮已加入）
  - removed：无
  - modified：`jp.go`、`README.md`（本轮内容变化；`jp_test.go`、`test/cases/jsonl.bats` 为基线后新增文件，本轮内容继续变化）
- 全部落在允许路径（jp.go、根目录 *_test.go、test/cases/、README.md）；无禁止文件改动。
- 禁止路径（.ariadne/、.claude/、.codex/、.trae/、.dev_sim_data/、.github/、scripts/、test/vendor/、test/compliance/、test/jp-compliance、go.mod、go.sum、Makefile）未改动。

## snapshot_recorded：passed

- source_snapshot：`f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074`（jp.go/go.mod/go.sum/Makefile，4 entries）。
- test_snapshot：`486c2caf0a91a63d1c2e9768836fa8c04d2017ff8eed2e1793e8c4149625fb8c`（jp_test.go/test/cases，3 entries）。
- review_snapshot：`0745c90efabd2e1ba15e7bdfc7e28478d02362f970a4e8141852c37df4131764`（112 entries）。
- review 基线：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries）。
- 原始响应、范围与生成时间见 `source.json` 与 `artifacts/dev-flow/worktree/scope.json`。
