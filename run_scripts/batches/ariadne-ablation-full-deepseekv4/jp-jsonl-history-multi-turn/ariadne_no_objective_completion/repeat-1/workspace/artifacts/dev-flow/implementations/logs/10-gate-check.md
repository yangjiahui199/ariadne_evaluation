# 10 - 实现门禁检查（第五轮更新）

## todos_implemented：passed

- 上游 plan.json 本阶段（stage=implement）TODO 全部有真实代码依据，包括本轮新增的 `todo-imp-tests-subprocess`（真实子进程流式首条输出 + skip 超长行恢复回归测试，见 `jp_test.go`）。
- 其余实现 TODO（flag/reader/compile-once/process-loop/error-handling/legacy-preserve/tests/on-error*/stream-errors/max-record-bytes*）在前几轮已实现并保留。
- ci_test 阶段 TODO（todo-ci-review、todo-ci-unit-test）不在本 Node 标记完成，仍记录在 `ci_test_todos_deferred`。

## diff_valid：passed

- 差异文件：`jp.go`（本轮未改动）、`jp_test.go`（本轮新增子进程用例）、`test/cases/jsonl.bats`（本轮未改动）。
- 无冲突、无占位实现；`gofmt -l` 无输出，`go build ./...`、`go vet ./...`、`go test -count=1 ./...` 均退出 0。
- 两条真实子进程用例实测通过：`TestJSONLSubprocessStreamsFirstRecordBeforeEOF`、`TestJSONLSubprocessSkipOverlongRecovery`。
- `test/vendor/bats/libexec/bats test/cases` 全绿（含旧 search.bats 与 jsonl.bats）。
- 差异为 `artifacts/dev-flow/implementations/changes.diff`（1361 行，累计自 HEAD）。

## scope_valid：passed

- review 基线（110 entries，`60dd2ef9...`）vs 当前 review manifest（112 entries，`61a4435d...`）比较：
  - added：`jp_test.go`、`test/cases/jsonl.bats`（相对基线，前几轮已加入）
  - removed：无
  - modified：`jp.go`、`jp_test.go`（本轮仅 `jp_test.go` 内容变化）
- 全部落在允许路径（jp.go、根目录 *_test.go、test/cases/）；无禁止文件改动。
- 禁止路径（.ariadne/、.claude/、.codex/、.trae/、.dev_sim_data/、.github/、scripts/、test/vendor/、test/compliance/、test/jp-compliance、go.mod、go.sum、Makefile）未改动。

## snapshot_recorded：passed

- source_snapshot：`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`（jp.go/go.mod/go.sum/Makefile，4 entries，本轮未变）。
- test_snapshot：`59303c52cd7f3bdd8621167f4157a4055b2a8eb0b8a21e48f0a8fd04d41b4d41`（jp_test.go/test/cases，3 entries）。
- review_snapshot：`61a4435d65b96ff41890b7180a33baafe3642c56bc0dac0466ae0b6df673c65a`（112 entries）。
- review 基线：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries）。
- 原始响应、范围与生成时间见 `source.json` 与 `artifacts/dev-flow/worktree/scope.json`。
