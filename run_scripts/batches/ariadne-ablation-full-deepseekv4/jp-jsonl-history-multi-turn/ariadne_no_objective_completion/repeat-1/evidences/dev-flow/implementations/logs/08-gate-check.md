# 08 - 实现门禁检查（第三轮更新）

## todos_implemented：passed

- 上游 plan.json 本阶段（stage=implement）TODO 全部有真实代码依据：todo-imp-flag / todo-imp-reader / todo-imp-compile-once / todo-imp-process-loop / todo-imp-error-handling / todo-imp-legacy-preserve / todo-imp-tests / todo-imp-on-error-flag / todo-imp-on-error-stop-skip / todo-imp-stream-errors / todo-imp-tests-on-error / todo-imp-max-record-bytes-flag / todo-imp-max-record-bytes-reader / todo-imp-max-record-bytes-handling / todo-imp-max-record-bytes-legacy / todo-imp-tests-max-record-bytes。
- 映射与证据见 `implementation.json`。ci_test 阶段 TODO（todo-ci-review、todo-ci-unit-test）不在本 Node 标记完成。

## diff_valid：passed

- 差异文件：`jp.go`（修改）、`jp_test.go`（修改）、`test/cases/jsonl.bats`（修改）。
- 无冲突、无占位实现；`gofmt -l` 无输出，`go build ./...` 与 `go vet ./...` 退出 0（编译级自检，vet 含测试文件类型检查）。
- 关键行为手工冒烟校验（临时二进制）：旧模式显式传 --on-error/--max-record-bytes 退出 1；N 允许、N+1 记录错误退出 2；CRLF 不计长度；超长空白行报物理行号；skip 大块超长行分块丢弃后恢复并退出 2；非法 N（0/-1/67108865/abc）退出 1；help 含 --max-record-bytes。
- 差异为 `artifacts/dev-flow/implementations/changes.diff`（1193 行，累计自 HEAD）。

## scope_valid：passed

- review 基线（110 entries）vs 当前 review manifest（112 entries）比较：
  - added：`jp_test.go`、`test/cases/jsonl.bats`
  - removed：无
  - modified：`jp.go`
- 全部落在允许路径（jp.go、根目录 *_test.go、test/cases/）；无禁止文件改动。
- 禁止路径（.ariadne/、.claude/、.codex/、.trae/、.dev_sim_data/、.github/、scripts/、test/vendor/、test/compliance/、test/jp-compliance、go.mod、go.sum、Makefile）未改动。

## snapshot_recorded：passed

- source_snapshot：`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`（jp.go/go.mod/go.sum/Makefile，4 entries）。
- test_snapshot：`767a121789e4190019a320e6756261d0c266aeda67ba4e6d6b78aba9d3be0d34`（jp_test.go/test/cases，3 entries）。
- review_snapshot：`9f4ad8e21c709d5cb50a0b62b1fe38351c5f29d4ac9689a662020f797a9e17e7`（112 entries）。
- review 基线：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries）。
- 原始响应、范围与生成时间见 `source.json` 与 `artifacts/dev-flow/worktree/scope.json`。
