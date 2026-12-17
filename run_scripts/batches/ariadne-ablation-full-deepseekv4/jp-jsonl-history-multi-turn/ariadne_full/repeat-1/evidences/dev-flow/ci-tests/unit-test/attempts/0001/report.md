# 单元测试与覆盖率报告（unit_test / attempts/0001）

## 结论：通过（passed）

- `go test ./...` 退出码 **0**（PASS，16 个测试函数/子测试全通过）。
- `go test -coverprofile=coverage.out ./...` 退出码 **0**，实测覆盖率 **51.4% of statements**（不设阈值）。
- 修复记录见 `recovery.jsonl`（首次 `go test` 因 `jp_test.go` 使用不存在的 `io.PipeReader.SetReadDeadline` 编译失败，已修复并重验通过）。

## 实测覆盖率

`go tool cover -func`：

| 函数 | 覆盖率 |
| --- | --- |
| errOut | 100.0% |
| runLegacy | 87.0% |
| runJSONL | 81.8% |
| trimLineEnding | 100.0% |
| main / runMainAndExit / errMsg / runMain | 0.0%（CLI 入口，依赖 os.Stdin/os.Stdout/os.Exit 与 cli.Context，未在单元测试中直接执行） |
| **total（statements）** | **51.4%** |

## 回归测试覆盖核验（对照需求验收点）

| 行为点 | 覆盖测试 |
| --- | --- |
| stdin 输入（io.Reader 接缝 + io.Pipe 流式） | `TestJSONLOrderAndCompact`、`TestJSONLStreamsEachCompleteRecord` |
| -f/--filename 输入（真实临时文件） | `TestJSONLFileInput` |
| 按输入顺序输出紧凑 JSON（含 null） | `TestJSONLOrderAndCompact`、`TestJSONLNullResult`、`TestJSONLNullLiteralRecord`、`TestJSONLStringResultStaysQuoted` |
| 空白行跳过但计入物理行号 | `TestJSONLBlankLinesSkipped`、`TestJSONLBadJSONReportsPhysicalLineNumber`（空白行后坏 JSON 报 line 3） |
| LF / CRLF / 末行无换行 | `TestJSONLOrderAndCompact`(LF)、`TestJSONLCRLFLineEndings`(CRLF)、`TestJSONLNoTrailingNewline` |
| 空输入不输出且退出 0 | `TestJSONLEmptyInput`（空/仅换行/仅空白行/CRLF 多组输入） |
| JMESPath 仅编译一次 | `TestJSONLCompileOnceFailsBeforeInput`（非法表达式先于输入失败）+ 代码结构核验（`jmespath.Compile` 在逐行循环外） |
| stdin 仍开启时立即流式输出 | `TestJSONLStreamsEachCompleteRecord`（io.Pipe 写入首条记录后、未关闭 stdin 即在超时内读到 `1\n`） |
| 坏 JSON 报错并非零退出停止 | `TestJSONLBadJSONReportsPhysicalLineNumber`、`TestJSONLBadJSONStopsProcessing` |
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
- TestLegacySingleDocPreserved（含 5 个子测试）— PASS
- TestLegacyErrors — PASS

## 原始证据

- `test.log`：`go test ./...` 原始输出
- `test_verbose.log`：`go test -v ./...` 原始输出
- `coverage.out`：`go test -coverprofile` 原始覆盖率文件
- `coverage_func.txt`：`go tool cover -func` 明细
- `test_snapshot.json`：测试文件快照 `1473803761f465f7b34eb00cc3fc524229fb7ca28fe932aba3f77bf9a7da4e47`
