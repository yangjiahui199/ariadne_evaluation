# unit_test 报告（attempt 0004）

## 快照

- source_snapshot：`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`
- test_snapshot：`59303c52cd7f3bdd8621167f4157a4055b2a8eb0b8a21e48f0a8fd04d41b4d41`
- go version：go1.24.4 linux/amd64

## 命令与退出码（真实执行）

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -coverprofile=coverage.out ./...` | 0 |

`go test -count=1 ./...` 输出：`ok github.com/jmespath/jp 1.318s`。

`go test -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 1.109s coverage: 51.5% of statements`。

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `51.5%`（statements，mode: set）。

主要函数覆盖：`parseMaxRecordBytes 100.0%`、`runJSONLStreams 85.7%`、`processJSONL 87.2%`、`newJSONLLineReader 100.0%`、`Next 96.4%`、`discardToEndOfLine 62.5%`、`trimLineEnding 100.0%`、`isBlankLine 100.0%`；未覆盖集中在 CLI 入口层 `main/runMainAndExit/errMsg/runMain/runSingle/writeResult/runJSONL`（由 bats CLI 用例另行覆盖，不计入 go test 覆盖率）。

覆盖率不设额外阈值，仅如实报告实测值 51.5%。

## 第 5 轮子进程回归测试核对

`go test -run 'TestJSONLSubprocess' -v ./...` 实测两个子进程用例均真实运行并通过：

```
=== RUN   TestJSONLSubprocessStreamsFirstRecordBeforeEOF
--- PASS: TestJSONLSubprocessStreamsFirstRecordBeforeEOF (0.46s)
=== RUN   TestJSONLSubprocessSkipOverlongRecovery
--- PASS: TestJSONLSubprocessSkipOverlongRecovery (0.45s)
PASS
```

- 流式用例：`go build` 出临时 jp 二进制后启动真实子进程，写首条记录后 stdin 保持开启即读到首条输出，随后关闭 stdin 使进程退出 0。
- skip 超长用例：`--jsonl --on-error=skip --max-record-bytes=4` 输入 [正常, 100000 字节超长, 正常]，退出码 2、stdout `1\n2\n`、stderr 报 `line 2`。

`go test -list '^Test' ./...` 实测 36 个测试函数，含既有 34 个用例与新增 2 个子进程用例；无用例被删除。

## 第 2/3/4 轮有效需求回归（基线）

- --jsonl 基础能力（逐行读取、LF/CRLF/末行无换行、空白行物理行号、null 输出、空输入退出 0、编译一次、流式输出）：`TestJSONLLineReader*`、`TestProcessJSONLBasic/Null/NullField/BlankLinesSkipped/EmptyInput`、`TestProcessJSONLStreamsBeforeEOF`、`TestJSONLInvalidExpressionFailsBeforeReadingInput`、`TestJSONLStreamsCompileOnceAndEvaluate`。
- --on-error=stop|skip、物理行号与退出码约定（2/3/0/1）、流读写错误退出 3：`TestProcessJSONLBadJSONStop/Skip`、`TestProcessJSONLSkipNoErrorExitsZero`、`TestProcessJSONLMultipleJSONValues`、`TestProcessJSONLTrailingGarbage`、`TestProcessJSONLEvalError`、`TestProcessJSONLStreamReadError/WriteError`、`TestJSONLStreamsInvalidOnError`。
- --max-record-bytes=N（默认 1048576、1..67108864、字节边界、CRLF、空白行、stop/skip 超长恢复、非法 N、旧模式拒绝）：`TestParseMaxRecordBytes`、`TestProcessJSONLMaxRecordBytes*`、`TestJSONLStreamsInvalidMaxRecordBytes`。

上述既有用例全部保留并继续通过，构成本轮回归基线。
