# 单元测试与覆盖率报告（unit_test / attempts/0006）

## 结论：通过（passed）

- `go test ./...` 退出码 0（未使用缓存，`-count=1`）。
- `go test -coverprofile=coverage.out ./...` 退出码 0，实测语句覆盖率 **87.1%**（statements，Go 默认口径；无阈值要求，仅报告实测值）。
- `go test -v ./...` 逐项 PASS（含 2 个真实子进程集成测试）。
- `make test`（既有 bats CLI 11 项 + JMESPath compliance）退出码 0，旧模式/既有测试套件继续通过。
- 本轮未发现本次需求导致的回归，未修改任何代码/测试/配置（`defect_fixed=null`）。

## 1. 实测覆盖率

- 口径：statement（Go `go tool cover -func` 总计）
- 数值：**87.1%**
- 命令：`go test -count=1 -coverprofile=coverage.out ./...`，随后 `go tool cover -func=coverage.out`

函数级覆盖：

```
main                    0.0%
newApp                  100.0%
runMainAndExit          0.0%
errMsg                  100.0%
errOut                  100.0%
validateOnError         100.0%
validateMaxRecordBytes  100.0%
runMain                 87.8%
resolveExpression       92.3%
runLegacy               87.0%
runJSONL                100.0%
runJSONLWithLimit       91.4%
readBoundedLine         88.0%
processJSONLRecord      75.0%
parseJSONLRecord        100.0%
trimLineEnding          80.0%
total:                  87.1%
```

（`main`/`runMainAndExit` 0.0% 因测试直接调用 `runMain`/核心函数、不经 `os.Exit` 包装，属预期；其余业务路径均有覆盖。）

## 2. 核验范围结果（累计全部 JSONL 需求）

| 核验项 | 结果 | 证据 |
| --- | --- | --- |
| stdin 逐行读取 + 按序紧凑输出 | 通过 | `TestJSONLOrderAndCompact` |
| 字符串结果保持引号 | 通过 | `TestJSONLStringResultStaysQuoted` |
| null 结果输出 `null`（含输入 `null` 配 `@`） | 通过 | `TestJSONLNullResult`、`TestJSONLNullLiteralRecord` |
| 空白行跳过 | 通过 | `TestJSONLBlankLinesSkipped` |
| 坏 JSON 报物理行号（含空白行占位） | 通过 | `TestJSONLBadJSONReportsPhysicalLineNumber`、`TestJSONLBlankLineStillCountsPhysicalLineNumber` |
| stop 遇坏 JSON 停止 | 通过 | `TestJSONLBadJSONStopsProcessing` |
| CRLF 行尾 | 通过 | `TestJSONLCRLFLineEndings` |
| 末行无换行 | 通过 | `TestJSONLNoTrailingNewline` |
| 空输入退出 0 | 通过 | `TestJSONLEmptyInput` |
| 表达式只编译一次（先于输入失败） | 通过 | `TestJSONLCompileOnceFailsBeforeInput` |
| `-f` 文件输入 | 通过 | `TestJSONLFileInput` |
| stdin 流式输出（io.Pipe，不等 EOF） | 通过 | `TestJSONLStreamsEachCompleteRecord` |
| `--on-error` 默认 stop | 通过 | `TestOnErrorFlagDefaultsToStop` |
| `--on-error` 取值校验 | 通过 | `TestValidateOnError` |
| stop 模式 4 类记录错误报行号/保留已输出/退出 2 | 通过 | `TestJSONLStopOnRecordErrors` |
| skip 模式 4 类记录错误跳过继续/最终退出 2 | 通过 | `TestJSONLSkipOnRecordErrors` |
| skip 无错误退出 0 | 通过 | `TestJSONLSkipNoErrorsExitsZero` |
| 流读错误退出 3 | 通过 | `TestJSONLReadErrorExitsThree` |
| 流写错误退出 3 | 通过 | `TestJSONLWriteErrorExitsThree` |
| 旧模式单文档保留（compact/unquoted/pretty） | 通过 | `TestLegacySingleDocPreserved` |
| 旧模式错误退出码 | 通过 | `TestLegacyErrors` |
| `--max-record-bytes` 默认 1048576 | 通过 | `TestMaxRecordBytesFlagDefaultsTo1MiB` |
| `--max-record-bytes` 范围/非法值校验 | 通过 | `TestValidateMaxRecordBytes` |
| 旧模式显式传 `--on-error`/`--max-record-bytes` 退出 1 | 通过 | `TestRunMainUsageErrors` |
| N 允许/N+1 记录错误（含无换行/CRLF） | 通过 | `TestJSONLMaxRecordBytesBoundary`、`NoTrailingNewline`、`CRLF` |
| 空白行先查长度 | 通过 | `TestJSONLMaxRecordBytesChecksBlankLines` |
| stop 遇超长行保留已输出退出 2 | 通过 | `TestJSONLMaxRecordBytesStopKeepsOutput` |
| skip 超长行有界丢弃继续退出 2 | 通过 | `TestJSONLMaxRecordBytesSkipDiscardsAndContinues`、`DiscardsLargeLineBounded` |
| 真实子进程：首条记录 stdin 开启即读到输出 | 通过 | `TestJPSubprocessStreamsFirstRecord` |
| 真实子进程：skip 超长行有界丢弃+恢复+退出 2 | 通过 | `TestJPSubprocessSkipOversizeRecovery` |
| JSONL 表达式入口（位置/`-e`/`--expr-file`） | 通过 | `TestRunMainJSONLExpressionEntries` |
| 两种入口同时提供退出 1 | 通过 | `TestRunMainJSONLExprEntryConflict` |
| 无表达式入口退出 1 | 通过 | `TestRunMainJSONLNoExpressionEntry` |
| 表达式语法错误退出 1（读取输入前） | 通过 | `TestRunMainJSONLExprSyntaxError` |
| `--ast`/实际开启 `--unquoted` 与 `--jsonl` 退出 1 | 通过 | `TestRunMainJSONLModeGuard` |
| `--unquoted=false` 不算开启（含覆盖环境变量） | 通过 | `TestRunMainJSONLUnquotedFalseNotEnabled` |
| 退出码 0/1/2（全 CLI 接线） | 通过 | `TestRunMainJSONLExitCodes` |
| 旧 CLI 行为不变（`-e` 优先、`--ast`、`--unquoted`） | 通过 | `TestRunMainLegacyPreserved` |

## 3. 真实子进程集成测试

- `TestJPSubprocessStreamsFirstRecord`：在临时目录 `go build` 被测程序，`exec.Command` 启动真实子进程，写首条记录后保持 stdin 开启即从 stdout 读到 `1`，再写第二条并关闭 stdin，等待退出；读/写均带 10s 超时，`t.Cleanup` 保证子进程与临时目录被清理。通过（0.48s）。
- `TestJPSubprocessSkipOversizeRecovery`：`--on-error=skip --max-record-bytes=16` 下超长行（1MiB+）有界丢弃、下一条正常记录仍输出 `2`、stderr 报 `line 1`（超长）与 `line 3`（坏 JSON，行号继续递增）、最终退出 2；30s 超时。通过（0.47s）。

## 4. 既有测试套件 / 旧模式回归

`make test` 退出码 0：bats `test/cases`（11 项：10 通过 + 1 skip）与 JMESPath compliance 全部通过。旧模式（非 `--jsonl`）与既有失败断言未被删除或弱化。

## 5. 附注

- 本轮只验证已提出需求，未追加新功能；未修改任何代码/测试/配置。
- 本轮不执行 CI 编译/部署/功能测试阶段，不执行 AB/CD；子进程集成测试在临时目录内 `go build -o <tmp>/jp .` 属测试自身准备，不视为 CI 编译阶段。
- 覆盖率不设阈值，仅报告实测值。
