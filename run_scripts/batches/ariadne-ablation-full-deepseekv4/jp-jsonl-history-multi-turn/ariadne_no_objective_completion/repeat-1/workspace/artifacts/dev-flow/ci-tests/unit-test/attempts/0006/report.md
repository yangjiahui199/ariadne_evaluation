# unit_test 报告（attempt 0006，第 7 轮验证）

## 快照

- source_snapshot：`dadd57e148f76ce6e5e0258256eac5dcc8115dd78543fdda32545f40749014f0`
- test_snapshot：`5962cb0f5da8d9517d50c5f3c4f606f9454f1040d86f8d9d6883ba9124e4d744`
- go version：go1.24.4 linux/amd64

> 源码/测试快照与第 6 轮一致，本轮无新增代码变更；`-count=1` 强制非缓存真实重跑。

## 命令与退出码（真实执行）

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 |

`go test -count=1 ./...` 输出：`ok github.com/jmespath/jp 4.241s`。

`go test -count=1 -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 3.497s coverage: 49.8% of statements`。

（`-count=1` 用于禁用缓存，等价于 `go test ./...` / `go test -coverprofile=coverage.out ./...` 的真实执行；两命令退出码均为 0。）

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `49.8%`（statements，mode: set）。

覆盖率不设额外阈值，仅如实报告实测值 49.8%。

## 测试函数核验（无删除/放宽断言）

`go test -list '^Test' ./...` 实测 42 个测试函数，与第 6 轮一致，逐一保留：

- 第 2 轮基础（`TestJSONLLineReader*`、`TestProcessJSONLBasic/Null/NullField/BlankLinesSkipped/EmptyInput`、`TestProcessJSONLStreamsBeforeEOF`、`TestJSONLInvalidExpressionFailsBeforeReadingInput`、`TestJSONLStreamsCompileOnceAndEvaluate`）。
- 第 3 轮 on-error 与退出码（`TestProcessJSONLBadJSONStop/Skip`、`TestProcessJSONLSkipNoErrorExitsZero`、`TestProcessJSONLMultipleJSONValues`、`TestProcessJSONLTrailingGarbage`、`TestProcessJSONLEvalError`、`TestProcessJSONLStreamReadError/WriteError`、`TestJSONLStreamsInvalidOnError`）。
- 第 4 轮 max-record-bytes（`TestParseMaxRecordBytes`、`TestProcessJSONLMaxRecordBytes*`、`TestJSONLStreamsInvalidMaxRecordBytes`）。
- 第 5 轮子进程级回归（`TestJSONLSubprocessStreamsFirstRecordBeforeEOF`、`TestJSONLSubprocessSkipOverlongRecovery`）。
- 第 6 轮表达式入口与组合限制（`TestJSONLSubprocessExprFile`、`TestJSONLSubprocessExprEntryConflict`、`TestJSONLSubprocessExprSyntaxError`、`TestJSONLSubprocessAstIncompat`、`TestJSONLSubprocessUnquotedIncompat`、`TestJSONLSubprocessUnquotedFalseAllowed`）。

42 个测试函数全部真实运行（`-count=1`）并通过，退出码 0；无测试函数被删除，无断言被删除/放宽。

## 结论

两条 go test 命令真实执行、退出码均为 0，实测 statement 覆盖率 49.8%（不设额外阈值）；第 2-6 轮累计需求的回归测试全部保留并继续通过。unit_test **passed**。
