# unit_test 报告（attempt 0003）

## 快照

- source_snapshot：`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`
- test_snapshot：`767a121789e4190019a320e6756261d0c266aeda67ba4e6d6b78aba9d3be0d34`
- go version：go1.24.4 linux/amd64

## 命令与退出码（真实执行）

| 命令 | 退出码 |
| --- | --- |
| `go test ./...` | 0 |
| `go test -coverprofile=coverage.out ./...` | 0 |

`go test ./...` 输出：`ok github.com/jmespath/jp 0.005s`。

`go test -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 0.012s coverage: 51.5% of statements`。

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `51.5%`（statements，mode: set）。

主要函数覆盖：`parseMaxRecordBytes 100.0%`、`runJSONLStreams 85.7%`、`processJSONL 87.2%`、`newJSONLLineReader 100.0%`、`Next 96.4%`、`discardToEndOfLine 62.5%`、`trimLineEnding 100.0%`、`isBlankLine 100.0%`；未覆盖集中在 CLI 入口层 `main/runMainAndExit/errMsg/runMain/runSingle/writeResult/runJSONL`（由 bats CLI 用例另行覆盖，不计入 go test 覆盖率）。

覆盖率不设额外阈值，仅如实报告实测值 51.5%。

## 重点核对（本轮新增 --max-record-bytes 语义）

- 默认 1048576、允许 1..67108864：`parseMaxRecordBytes` 范围校验（`TestParseMaxRecordBytes`、`TestJSONLStreamsInvalidMaxRecordBytes` 覆盖 0/-1/67108865/abc/""/1.5，非法退出 1 且不读输入）。
- 长度按原始字节计且不含 LF/CRLF：`TestJSONLLineReaderLF/CRLF`、`TestProcessJSONLMaxRecordBytesBoundary/CRLF`。
- 长度 N 允许、N+1 按记录错误：`TestProcessJSONLMaxRecordBytesBoundary`（N=4 允许、5 报 line 1 退出 2）。
- 空白行先检查长度：`TestProcessJSONLMaxRecordBytesBlankLine`（超长空白行报 line 2 且不输出）。
- stop 遇超长行退出 2：`TestProcessJSONLMaxRecordBytesStop`（保留已输出 "1"，line 2 报错退出 2）。
- skip 有界丢弃超长行后继续且最终退出 2、不整行驻留内存：`TestProcessJSONLMaxRecordBytesSkipRecovery`、`TestProcessJSONLMaxRecordBytesSkipLargeDiscard`（100000 字节超长行分块丢弃后继续输出下一记录）。
- 非法 N 与旧模式显式传 --on-error/--max-record-bytes 报用法错误退出 1：`TestJSONLStreamsInvalidMaxRecordBytes` 与 bats `legacy mode rejects --on-error / --max-record-bytes`。

## 既有能力回归

- JSONL 基础读取/输出、null、空白行物理行号、LF/CRLF/末行无换行、空输入退出 0、编译一次、流式输出：`TestJSONLLineReader*`、`TestProcessJSONL*`、`TestProcessJSONLStreamsBeforeEOF`、`TestJSONLInvalidExpressionFailsBeforeReadingInput`、`TestJSONLStreamsCompileOnceAndEvaluate`。
- --on-error=stop|skip 语义、物理行号与退出码约定（2/3/0/1）、流读写错误退出 3：`TestProcessJSONLBadJSONStop/Skip`、`TestProcessJSONLEvalError`、`TestProcessJSONLStreamReadError/WriteError`、`TestJSONLStreamsInvalidOnError`。

## CLI 回归（bats，本地，佐证旧模式与 CLI 层行为）

`go build -o jp .`（退出 0）后运行 `test/vendor/bats/libexec/bats test/cases`：`1..42` 全部 ok（31 个 --jsonl/--on-error/--max-record-bytes 用例 + 11 个旧 search.bats 用例，其中 1 个 skip），退出码 0。
