# 单元测试与覆盖率报告（unit_test / attempts/0002）

## 结论：通过（passed）

- `go test ./...` 退出码 **0**（PASS）。
- `go test -coverprofile=coverage.out ./...` 退出码 **0**，实测覆盖率 **64.8% of statements**（不设阈值）。
- 无修复记录：本轮在当前代码（`--jsonl` + `--on-error=stop|skip`）上直接通过，无需自愈。

## 实测覆盖率

`go tool cover -func`：

| 函数 | 覆盖率 |
| --- | --- |
| main | 0.0% |
| newApp | 100.0% |
| runMainAndExit | 0.0% |
| errMsg | 0.0% |
| errOut | 100.0% |
| validateOnError | 100.0% |
| runMain | 0.0% |
| runLegacy | 87.0% |
| runJSONL | 90.3% |
| processJSONLRecord | 75.0% |
| parseJSONLRecord | 100.0% |
| trimLineEnding | 100.0% |
| **total（statements）** | **64.8%** |

（main / runMainAndExit / errMsg / runMain 为 CLI 入口，依赖 os.Stdin/os.Stdout/os.Exit 与 cli.Context，未在单元测试中直接执行。）

## 回归测试覆盖核验（对照本轮验证范围）

### --on-error 行为点

| 行为点 | 覆盖测试 |
| --- | --- |
| 默认 stop | `TestOnErrorFlagDefaultsToStop` |
| 非法取值退出 1 | `TestValidateOnError`（stop/skip=0；foo/空/STOP/Skip=1） |
| 坏 JSON 报物理行号 | `TestJSONLStopOnRecordErrors/bad json`、`TestJSONLSkipOnRecordErrors/bad json`、`TestJSONLBadJSONReportsPhysicalLineNumber` |
| 同一行多个 JSON 值报行号 | `TestJSONLStopOnRecordErrors/multiple values`、`TestJSONLSkipOnRecordErrors/multiple values` |
| 尾随垃圾报行号 | `TestJSONLStopOnRecordErrors/trailing garbage`、`TestJSONLSkipOnRecordErrors/trailing garbage` |
| 单条求值错误报行号 | `TestJSONLStopOnRecordErrors/eval error`、`TestJSONLSkipOnRecordErrors/eval error` |
| stop 保留已输出并首错即停退出 2 | `TestJSONLStopOnRecordErrors`、`TestJSONLBadJSONStopsProcessing` |
| skip 跳错继续、出现记录错误最终退出 2 | `TestJSONLSkipOnRecordErrors` |
| skip 无错误退出 0 | `TestJSONLSkipNoErrorsExitsZero` |
| 流读错误退出 3（stop/skip 均测） | `TestJSONLReadErrorExitsThree` |
| 流写错误退出 3（stop/skip 均测） | `TestJSONLWriteErrorExitsThree` |

### 既有 JSONL 有效需求

| 行为点 | 覆盖测试 |
| --- | --- |
| stdin 逐行输入 + 按序紧凑输出（含 null） | `TestJSONLOrderAndCompact`、`TestJSONLNullResult`、`TestJSONLNullLiteralRecord`、`TestJSONLStringResultStaysQuoted` |
| -f/--filename 逐行输入 | `TestJSONLFileInput`（真实临时文件） |
| 空白行跳过 | `TestJSONLBlankLinesSkipped` |
| 空白行跳过但计入物理行号 | `TestJSONLBlankLineStillCountsPhysicalLineNumber`（空白行后坏 JSON 报 line 4） |
| LF / CRLF / 末行无换行 | `TestJSONLOrderAndCompact`(LF)、`TestJSONLCRLFLineEndings`(CRLF)、`TestJSONLNoTrailingNewline` |
| 空输入不输出退出 0 | `TestJSONLEmptyInput`（空/仅换行/仅空白行/CRLF 多组） |
| JMESPath 仅编译一次 | `TestJSONLCompileOnceFailsBeforeInput` + 代码结构核验（`jmespath.Compile` 在循环外） |
| stdin 仍开启时立即流式输出 | `TestJSONLStreamsEachCompleteRecord`（io.Pipe 写入首条后、未关闭 stdin 即在超时内读到 `1\n`） |
| 旧模式保留 | `TestLegacySingleDocPreserved`（quoted/unquoted/subexpr/compact/pretty）、`TestLegacyErrors`（坏表达式退出 1、坏输入退出 2） |

## 测试清单（go test -v）

- TestJSONLOrderAndCompact — PASS
- TestJSONLStringResultStaysQuoted — PASS
- TestJSONLNullResult — PASS
- TestJSONLNullLiteralRecord — PASS
- TestJSONLBlankLinesSkipped — PASS
- TestJSONLBadJSONReportsPhysicalLineNumber — PASS
- TestJSONLBadJSONStopsProcessing — PASS
- TestJSONLCRLFLineEndings — PASS
- TestJSONLNoTrailingNewline — PASS
- TestJSONLEmptyInput — PASS
- TestJSONLCompileOnceFailsBeforeInput — PASS
- TestJSONLFileInput — PASS
- TestJSONLStreamsEachCompleteRecord — PASS
- TestOnErrorFlagDefaultsToStop — PASS
- TestValidateOnError — PASS
- TestJSONLStopOnRecordErrors（4 子测试）— PASS
- TestJSONLSkipOnRecordErrors（4 子测试）— PASS
- TestJSONLSkipNoErrorsExitsZero — PASS
- TestJSONLBlankLineStillCountsPhysicalLineNumber — PASS
- TestJSONLReadErrorExitsThree — PASS
- TestJSONLWriteErrorExitsThree — PASS
- TestLegacySingleDocPreserved（5 子测试）— PASS
- TestLegacyErrors — PASS

## 原始证据

- `test.log`：`go test ./...` 原始输出
- `test_verbose.log`：`go test -v ./...` 原始输出
- `coverage.out`：`go test -coverprofile` 原始覆盖率文件
- `coverage_func.txt`：`go tool cover -func` 明细
- `test_exit.txt`：退出码 0
- `test_snapshot.json`：测试文件快照 `06bc30da967b9b90023f13621a3f91eda7ed4e4d7527f87c0da1010ff68d0864`
