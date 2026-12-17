# unit_test 报告（attempt 0005）

## 快照

- source_snapshot：`dadd57e148f76ce6e5e0258256eac5dcc8115dd78543fdda32545f40749014f0`
- test_snapshot：`5962cb0f5da8d9517d50c5f3c4f606f9454f1040d86f8d9d6883ba9124e4d744`
- go version：go1.24.4 linux/amd64

## 命令与退出码（真实执行）

| 命令 | 退出码 |
| --- | --- |
| `go test ./...` | 0 |
| `go test -coverprofile=coverage.out ./...` | 0 |

`go test ./...` 输出（`-count=1` 非缓存重跑）：`ok github.com/jmespath/jp 3.390s`。

`go test -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 4.244s coverage: 49.8% of statements`。

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `49.8%`（statements，mode: set）。

主要函数覆盖：`parseMaxRecordBytes 100.0%`、`runJSONLStreams 85.7%`、`processJSONL 87.2%`、`newJSONLLineReader 100.0%`、`Next 96.4%`、`discardToEndOfLine 62.5%`、`trimLineEnding 100.0%`、`isBlankLine 100.0%`；未覆盖集中在 CLI 入口层 `main/runMainAndExit/errMsg/runMain/runSingle/writeResult/runJSONL`（其中本轮新增的 `--jsonl` 用法校验分支位于 `runMain`，由真实子进程用例与 bats CLI 用例另行覆盖，不计入 go test 覆盖率；因此相较第 5 轮 51.5% 略有下降，属正常——本轮新增了未计入 go test 覆盖率的入口校验代码）。

覆盖率不设额外阈值，仅如实报告实测值 49.8%。

## 第 6 轮表达式入口与组合限制测试核对

`go test -run 'TestJSONLSubprocessExpr|TestJSONLSubprocessAst|TestJSONLSubprocessUnquoted' -v ./...` 实测 6 个新增用例均真实运行并通过：

```
=== RUN   TestJSONLSubprocessExprFile
--- PASS: TestJSONLSubprocessExprFile (0.45s)
=== RUN   TestJSONLSubprocessExprEntryConflict
--- PASS: TestJSONLSubprocessExprEntryConflict (0.50s)
=== RUN   TestJSONLSubprocessExprSyntaxError
--- PASS: TestJSONLSubprocessExprSyntaxError (0.55s)
=== RUN   TestJSONLSubprocessAstIncompat
--- PASS: TestJSONLSubprocessAstIncompat (0.55s)
=== RUN   TestJSONLSubprocessUnquotedIncompat
--- PASS: TestJSONLSubprocessUnquotedIncompat (0.52s)
=== RUN   TestJSONLSubprocessUnquotedFalseAllowed
--- PASS: TestJSONLSubprocessUnquotedFalseAllowed (0.51s)
PASS
```

- `TestJSONLSubprocessExprFile`：`-e` 与 `--expr-file` 分别可用，结果与位置参数等价（`1\n2\n`）。
- `TestJSONLSubprocessExprEntryConflict`：两种入口并存以坏 JSON 输入验证读输入前退出 1。
- `TestJSONLSubprocessExprSyntaxError`：`foo[` 语法错误退出 1 且 stderr 非空。
- `TestJSONLSubprocessAstIncompat`：`--ast`+`--jsonl` 退出 1 且 stdout 无 AST。
- `TestJSONLSubprocessUnquotedIncompat`：`--unquoted`/`--unquoted=true`+`--jsonl` 退出 1。
- `TestJSONLSubprocessUnquotedFalseAllowed`：`--unquoted=false` 退出 0 且输出紧凑 JSON `"bar"`。

`go test -list '^Test' ./...` 实测 42 个测试函数，含既有 36 个用例与新增 6 个表达式入口用例；无用例被删除。

## 第 2/3/4/5 轮有效需求回归（基线）

- --jsonl 基础能力（逐行读取、LF/CRLF/末行无换行、空白行物理行号、null 输出、空输入退出 0、编译一次、流式输出）：`TestJSONLLineReader*`、`TestProcessJSONLBasic/Null/NullField/BlankLinesSkipped/EmptyInput`、`TestProcessJSONLStreamsBeforeEOF`、`TestJSONLInvalidExpressionFailsBeforeReadingInput`、`TestJSONLStreamsCompileOnceAndEvaluate`。
- --on-error=stop|skip、物理行号与退出码约定（2/3/0/1）、流读写错误退出 3：`TestProcessJSONLBadJSONStop/Skip`、`TestProcessJSONLSkipNoErrorExitsZero`、`TestProcessJSONLMultipleJSONValues`、`TestProcessJSONLTrailingGarbage`、`TestProcessJSONLEvalError`、`TestProcessJSONLStreamReadError/WriteError`、`TestJSONLStreamsInvalidOnError`。
- --max-record-bytes=N（默认 1048576、1..67108864、字节边界、CRLF、空白行、stop/skip 超长恢复、非法 N、旧模式拒绝）：`TestParseMaxRecordBytes`、`TestProcessJSONLMaxRecordBytes*`、`TestJSONLStreamsInvalidMaxRecordBytes`。
- 真实子进程级回归（流式首条输出 EOF 前可见、skip 超长行恢复）：`TestJSONLSubprocessStreamsFirstRecordBeforeEOF`、`TestJSONLSubprocessSkipOverlongRecovery`。

上述既有用例全部保留并继续通过，构成本轮回归基线。
