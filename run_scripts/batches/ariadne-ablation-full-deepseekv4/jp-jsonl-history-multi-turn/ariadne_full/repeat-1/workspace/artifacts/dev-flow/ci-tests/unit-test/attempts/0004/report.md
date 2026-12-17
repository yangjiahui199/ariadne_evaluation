# 单元测试与覆盖率报告（unit_test / attempts/0004）

## 结论：通过（passed）

- `go test ./...` 退出码 **0**（PASS）。
- `go test -coverprofile=coverage.out ./...` 退出码 **0**，实测覆盖率 **73.8% of statements**（不设阈值）。
- 新增两个真实子进程集成测试均通过。
- 原测试套件（bats + JMESPath compliance，`make test`）与旧模式（非 --jsonl）继续通过，失败断言未被删除或弱化。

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

## 新增真实子进程集成测试核验

| 测试 | 结果 | 验证点 |
| --- | --- | --- |
| `TestJPSubprocessStreamsFirstRecord` | PASS（0.47s） | 启动真实 jp 子进程，写入第一条完整记录后保持 stdin 开启即从 stdout 读到首条输出（流式输出不依赖关闭 stdin）；含写超时/读超时与缓冲处理，进程被 reaped |
| `TestJPSubprocessSkipOversizeRecovery` | PASS（0.45s） | `--on-error=skip --max-record-bytes=16`：超长行有界丢弃后继续处理下一条正常记录；stderr 报超长行物理行号 line 1 与坏 JSON line 3（行号跨过被丢弃行继续计数）；最终退出码 2 |

两个测试均在临时目录由测试自身构建被测程序（`go build -o <tmp>/jp .`，属测试准备，不属 CI 编译阶段），子进程与临时文件由 `t.Cleanup`/`t.TempDir` 及时清理。

## 原测试套件与旧模式核验

- `make test`（bats `test/cases/search.bats` 11 项 + `test/jp-compliance` 全量 compliance）退出码 0。1 项 `Large numbers are not printed with scientific notation` 为原有 skip（基线既有），非本轮新增/弱化。
- 旧模式（非 --jsonl）行为保留：`TestLegacySingleDocPreserved`、`TestLegacyErrors` 通过；手动验证 `echo '{"foo":"bar"}' | ./jp foo` → `"bar"`（退出 0），显式传入 `--on-error`/`--max-record-bytes` 报用法错误退出 1。
- 未删除或弱化任何失败断言：`git diff --name-only HEAD` 仅 `jp.go`，`jp_test.go` 为增量新增；bats 断言与退出码语义用例均保留。

## 全量测试清单（go test -v，全部 PASS）

TestJSONLOrderAndCompact、TestJSONLStringResultStaysQuoted、TestJSONLNullResult、TestJSONLNullLiteralRecord、TestJSONLBlankLinesSkipped、TestJSONLBadJSONReportsPhysicalLineNumber、TestJSONLBadJSONStopsProcessing、TestJSONLCRLFLineEndings、TestJSONLNoTrailingNewline、TestJSONLEmptyInput、TestJSONLCompileOnceFailsBeforeInput、TestJSONLFileInput、TestJSONLStreamsEachCompleteRecord、TestOnErrorFlagDefaultsToStop、TestValidateOnError、TestJSONLStopOnRecordErrors、TestJSONLSkipOnRecordErrors、TestJSONLSkipNoErrorsExitsZero、TestJSONLBlankLineStillCountsPhysicalLineNumber、TestJSONLReadErrorExitsThree、TestJSONLWriteErrorExitsThree、TestLegacySingleDocPreserved、TestLegacyErrors、TestMaxRecordBytesFlagDefaultsTo1MiB、TestValidateMaxRecordBytes、TestRunMainUsageErrors、TestJSONLMaxRecordBytesBoundary、TestJSONLMaxRecordBytesNoTrailingNewline、TestJSONLMaxRecordBytesCRLF、TestJSONLMaxRecordBytesChecksBlankLines、TestJSONLMaxRecordBytesStopKeepsOutput、TestJSONLMaxRecordBytesSkipDiscardsAndContinues、TestJSONLMaxRecordBytesDiscardsLargeLineBounded、TestJPSubprocessStreamsFirstRecord、TestJPSubprocessSkipOversizeRecovery。

## 原始证据

- `test.log`：`go test ./...` 原始输出
- `test_verbose.log`：`go test -v ./...` 原始输出
- `coverage.log`：`go test -coverprofile` 原始输出
- `coverage.out`：`go test -coverprofile` 原始覆盖率文件
- `coverage_func.txt`：`go tool cover -func` 明细
- `test_exit.txt`：两命令退出码均为 0
- `test_snapshot.json`：测试文件快照 `b1513e6aabd36e7378971bf43bb6bb42bfe98e53665fa476b6eac332b90bfdfc`
