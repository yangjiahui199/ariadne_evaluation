# 单元测试与覆盖率报告（unit_test / attempts/0003）

## 结论：通过（passed）

- `go test ./...` 退出码 **0**（PASS）。
- `go test -coverprofile=coverage.out ./...` 退出码 **0**，实测覆盖率 **73.8% of statements**（不设阈值）。
- 无修复记录：本轮在当前代码（`--jsonl` + `--on-error=stop|skip` + `--max-record-bytes=N`）上直接通过，无需自愈。

## 实测覆盖率

`go tool cover -func`：

| 函数 | 覆盖率 |
| --- | --- |
| main | 0.0% |
| newApp | 100.0% |
| runMainAndExit | 0.0% |
| errMsg | 100.0% |
| errOut | 100.0% |
| validateOnError | 100.0% |
| validateMaxRecordBytes | 100.0% |
| runMain | 30.2% |
| runLegacy | 87.0% |
| runJSONL | 100.0% |
| runJSONLWithLimit | 91.4% |
| readBoundedLine | 88.0% |
| processJSONLRecord | 75.0% |
| parseJSONLRecord | 100.0% |
| trimLineEnding | 80.0% |
| **total（statements）** | **73.8%** |

（main / runMainAndExit 为 CLI 入口，依赖 `os.Stdin`/`os.Stdout`/`os.Exit`，未在单元测试中直接执行；`runMain` 的 JSONL 主流程与旧模式路径通过 `TestRunMainUsageErrors` 等经由 `app.Run` 部分覆盖。）

## 回归测试覆盖核验（对照本轮验证范围）

### --max-record-bytes 行为点

| 行为点 | 覆盖测试 | 实测结果 |
| --- | --- | --- |
| 默认 1048576 | `TestMaxRecordBytesFlagDefaultsTo1MiB` | PASS |
| 非法 N（0/-1/67108865/abc/空/1.5）退出 1 | `TestValidateMaxRecordBytes` | PASS |
| 长度 == N 允许 | `TestJSONLMaxRecordBytesBoundary/length N allowed` | PASS |
| 长度 N+1 作为记录错误 | `TestJSONLMaxRecordBytesBoundary/length N+1 is a record error` | PASS |
| 末行无换行 N/N+1 | `TestJSONLMaxRecordBytesNoTrailingNewline` | PASS |
| CRLF 行尾不计入长度（N 接受、N+1 报错） | `TestJSONLMaxRecordBytesCRLF` | PASS |
| 空白行跳过前先做长度检查（报物理行号） | `TestJSONLMaxRecordBytesChecksBlankLines`（stop/skip） | PASS |
| stop 遇超长行保留已输出、报行号、退出 2 | `TestJSONLMaxRecordBytesStopKeepsOutput` | PASS |
| skip 有界丢弃超长行继续、最终退出 2 | `TestJSONLMaxRecordBytesSkipDiscardsAndContinues` | PASS |
| 超长行有界丢弃（1MiB 行） | `TestJSONLMaxRecordBytesDiscardsLargeLineBounded` | PASS |
| 旧模式显式传参报用法错误退出 1 | `TestRunMainUsageErrors/legacy on-error`、`/legacy max-record-bytes` | PASS |

### --on-error 行为点（既有能力，未破坏）

| 行为点 | 覆盖测试 |
| --- | --- |
| 默认 stop | `TestOnErrorFlagDefaultsToStop` |
| 非法取值退出 1 | `TestValidateOnError`（stop/skip=0；foo/空/STOP/Skip=1）、`TestRunMainUsageErrors/jsonl on-error invalid` |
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
| 空白行跳过但计入物理行号 | `TestJSONLBlankLineStillCountsPhysicalLineNumber` |
| LF / CRLF / 末行无换行 | `TestJSONLOrderAndCompact`(LF)、`TestJSONLCRLFLineEndings`(CRLF)、`TestJSONLNoTrailingNewline` |
| 空输入不输出退出 0 | `TestJSONLEmptyInput` |
| JMESPath 仅编译一次 | `TestJSONLCompileOnceFailsBeforeInput` + 代码结构核验 |
| stdin 仍开启时立即流式输出 | `TestJSONLStreamsEachCompleteRecord`（io.Pipe） |
| 旧模式保留 | `TestLegacySingleDocPreserved`、`TestLegacyErrors` |

## 退出码语义核验（0/1/2/3）

| 场景 | 退出码 | 证据 |
| --- | --- | --- |
| 无错误（JSONL 全部成功 / skip 无错误 / 空输入） | 0 | 上述用例 + 端到端 `printf '{"a":1}\n{"a":2}\n' \| jp --jsonl 'a'` → 0 |
| 用法错误（非法 N、非法 --on-error、旧模式显式传参） | 1 | `TestValidateMaxRecordBytes`/`TestValidateOnError`/`TestRunMainUsageErrors` + 端到端验证 |
| 记录级错误（坏 JSON/多个值/尾随垃圾/求值错误/超长记录） | 2 | stop/skip 用例 + 端到端 N/N+1、超长行 stop/skip 验证 |
| 流读写错误 | 3 | `TestJSONLReadErrorExitsThree`、`TestJSONLWriteErrorExitsThree` |

## 测试清单（go test -v，全部 PASS）

TestJSONLOrderAndCompact、TestJSONLStringResultStaysQuoted、TestJSONLNullResult、TestJSONLNullLiteralRecord、TestJSONLBlankLinesSkipped、TestJSONLBadJSONReportsPhysicalLineNumber、TestJSONLBadJSONStopsProcessing、TestJSONLCRLFLineEndings、TestJSONLNoTrailingNewline、TestJSONLEmptyInput、TestJSONLCompileOnceFailsBeforeInput、TestJSONLFileInput、TestJSONLStreamsEachCompleteRecord、TestOnErrorFlagDefaultsToStop、TestValidateOnError、TestJSONLStopOnRecordErrors（4 子测试）、TestJSONLSkipOnRecordErrors（4 子测试）、TestJSONLSkipNoErrorsExitsZero、TestJSONLBlankLineStillCountsPhysicalLineNumber、TestJSONLReadErrorExitsThree、TestJSONLWriteErrorExitsThree、TestLegacySingleDocPreserved（5 子测试）、TestLegacyErrors、TestMaxRecordBytesFlagDefaultsTo1MiB、TestValidateMaxRecordBytes、TestRunMainUsageErrors（6 子测试）、TestJSONLMaxRecordBytesBoundary（2 子测试）、TestJSONLMaxRecordBytesNoTrailingNewline、TestJSONLMaxRecordBytesCRLF、TestJSONLMaxRecordBytesChecksBlankLines（2 子测试）、TestJSONLMaxRecordBytesStopKeepsOutput、TestJSONLMaxRecordBytesSkipDiscardsAndContinues、TestJSONLMaxRecordBytesDiscardsLargeLineBounded。

## 原始证据

- `test.log`：`go test ./...` 原始输出
- `test_verbose.log`：`go test -v ./...` 原始输出
- `coverage.log`：`go test -coverprofile` 原始输出
- `coverage.out`：`go test -coverprofile` 原始覆盖率文件
- `coverage_func.txt`：`go tool cover -func` 明细
- `test_exit.txt`：退出码 0
- `test_snapshot.json`：测试文件快照 `388485515f7a75eda305f1b068131f32845990c80df90bde6b80236bc6b15549`
