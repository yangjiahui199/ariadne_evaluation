# unit_test attempt 0007 (--query-alias, re-verification of turn 8 candidate)

- generated_at: 2026-11-27T21:49:22Z
- source_snapshot: `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`
- test_snapshot: `bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2`

## 结论：passed

- `go test -count=1 ./...`：退出 0，69 个测试全部通过。
- `go test -count=1 -coverprofile=coverage.out ./...`：退出 0，实测语句覆盖率 **34.8%**。
- `gofmt -l jp.go jp_test.go`：退出 0，输出为空（格式干净）。
- `go vet ./...`：退出 0，干净。

## 覆盖率明细（statements）

| 函数 | 覆盖率 |
| --- | --- |
| main | 0.0% |
| runMainAndExit | 0.0% |
| errMsg | 0.0% |
| runMain | 0.0% |
| runJSONL | 0.0% |
| processJSONL | 95.2% |
| readRecordLine | 82.1% |
| **total** | **34.8%** |

`main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL` 在进程内 profile 中为 0.0%，由 CLI 子进程 exec 测试（`runJP` 通过 `go build` 出真实 jp 二进制并执行）覆盖，不计入 profile；这与 turn 6/7 口径一致。无覆盖率阈值要求。

## --query-alias 专项回归（本次新增/关键）

- `TestQueryAliasTableValues`：钉死 `queryAliases` 仅含 3 条目，且值与原表一致。
- `TestCLIJSONLQueryAliasMapping`：三别名求值结果与直接使用对应 JMESPath 表达式一致。
- `TestCLIJSONLQueryAliasUnknown`：alias_k001 / alias_k999 / bogus 均退出 1。
- `TestCLIJSONLQueryAliasPositionalConflict`：与位置表达式同时给出退出 1。
- `TestCLIJSONLQueryAliasExprFileConflict`：与 -e/--expr-file 同时给出退出 1。
- `TestCLIOldModeQueryAlias`：旧模式使用 --query-alias 退出 1。
- help 断言：--query-alias 在 --help 中可见。

既有 JSONL（jsonl/on-error/max-record-bytes/表达式入口/组合冲突）与旧模式回归全部保留并通过。
