# unit_test 报告（attempt 0004）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -coverprofile=coverage.out ./...` → **54.9% of statements**（总语句覆盖率）
- 明细（`go tool cover -func=coverage.out`）：

| 函数 | 覆盖率 |
| --- | --- |
| errMsgTo | 100.0% |
| validateOnError | 100.0% |
| validateLegacyJSONLFlags | 100.0% |
| validateMaxRecordBytes | 100.0% |
| runJSONLFrom | 100.0% |
| processJSONL | 81.5% |
| readRecordLine | 100.0% |
| appendBounded | 100.0% |
| trimLineTerminator | 100.0% |
| decodeLine | 100.0% |
| writeResult | 85.7% |
| compileExpression | 75.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp (1.126s) |
| `go test -coverprofile=coverage.out ./...` | 0 | coverage: 54.9% of statements |
| `go test -count=1 -run TestJSONLEndToEnd -v ./...` | 0 | 两个端到端用例均 PASS |
| `go build ./...`（本地，供 bats 使用） | 0 | 生成 ./jp |
| `go vet ./...` | 0 | 无告警 |
| `make test` | 0 | 34 bats 用例全过 + JMESPath compliance 全过 |

## 端到端真实子进程回归测试（REQ-26..REQ-29 / AC-23..AC-26）

- `TestJSONLEndToEndStreamsBeforeStdinClose` → **PASS**（0.58s）：启动真实 `jp --jsonl @` 子进程，写入第一条完整记录 `{"a":1}\n` 后保持 stdin 开启，`readLineWithTimeout` 在 5s 超时窗口内立即读得首条完整输出 `{"a":1}\n`（早于写入第二条记录/关闭 stdin），证明 JSONL 流式输出不依赖关闭 stdin（不等 EOF、不整读入内存）；随后写入第二条并关闭 stdin，剩余输出为 `{"a":2}\n`、退出码 0。
- `TestJSONLEndToEndSkipOverlongLineRecovers` → **PASS**（0.41s）：启动真实 `jp --jsonl --on-error=skip --max-record-bytes=5 @` 子进程，注入 `1\n\n"abcdef"\n2\n`（第 1 行有效、第 2 行空白、第 3 行 8 字节超长、第 4 行有效），断言 stdout=`1\n2\n`、stderr 含 `line 3`（空白行计入物理行号）、退出码 2，证明 skip 模式遇超长行后有界丢弃并继续处理下一条正常记录。
- 子进程管理：`buildJP` 在 `t.TempDir` 准备可执行文件，`startJP` 建立管道并注册 `t.Cleanup` 兜底 Kill，`finish` 关闭 stdin、读净 stdout 并 `Wait` 回收；交互读/写与进程退出均带 5s/15s 超时，无残留子进程、无超时告警。

## 行为验证覆盖（既有回归 + --on-error/--max-record-bytes + 端到端）

- **既有 JSONL 基础能力不回归**（REQ-24 / AC-21）：`TestJSONLMultiLineScenarios`、`TestJSONLEmptyAndWhitespaceInput`、`TestJSONLReaderAndFileSourcesEquivalent`、`TestJSONLStreamsEachRecordImmediately`、`TestJSONLInvalidExpressionFailsBeforeReading` 全部通过。
- **既有 --on-error=stop|skip 语义不回归**（REQ-24 / AC-21）：`TestJSONLStopReportsLineNumberForRecordErrors`、`TestJSONLStopStopsAtFirstErrorAndPreservesOutput`、`TestJSONLSkipSkipsAndContinuesReturningTwo`、`TestJSONLSkipMultipleErrorsStillExitsTwo`、`TestJSONLSkipAllValidExitsZero` 全部通过。
- **--max-record-bytes 增量**（REQ-20..REQ-22 / AC-17..AC-19）：`TestValidateMaxRecordBytes`、`TestJSONLMaxRecordBytesBoundary`、`TestJSONLMaxRecordBytesCRLF`、`TestJSONLMaxRecordBytesBlankLine`、`TestJSONLMaxRecordBytesStopAndSkipRecovery`、`TestReadRecordLineDoesNotAccumulateOverlongRecord`、`TestTrimLineTerminator` 全部通过。
- **流式读写错误退出 3 / 无错误退出 0**（REQ-18/REQ-19）：`TestJSONLStreamReadErrorExitsThree`、`TestJSONLStreamWriteErrorExitsThree`、`TestJSONLFlushErrorExitsThree` 全部通过。
- **旧模式不回归**（REQ-11 / AC-08）：`make test` 中既有 `search.bats`（11 项，1 项既有 skip）与 JMESPath compliance 全部通过。
- **未删除失败断言**（REQ-30 / AC-27）：`git diff` 显示 `jp.go` 仅有新增/迁移无删除断言；`test/cases/search.bats` 与 `test/compliance/*` 的 sha256 与基线一致（未改动）；`jp_test.go` 与 `test/cases/jsonl.bats` 为新增文件。
- **不使用参考别名表**（REQ-14）：`grep -rn 'alias_k' jp.go jp_test.go test/` 无命中。

## 附：原始覆盖率文件

- `artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out`
- `artifacts/dev-flow/ci-tests/unit-test/attempts/0004/raw/cover_func.txt`
