# unit_test 报告（attempt 0003）

- 状态：passed
- 命令与退出码：
  - `go test ./...` → `ok github.com/jmespath/jp`，退出码 0。
  - `go test -coverprofile=coverage.out ./...` → `ok github.com/jmespath/jp`，退出码 0，coverage 46.4% of statements。
- 覆盖率口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，经 `go tool cover -func=coverage.out` 报告。

## 实测语句覆盖率

- statement coverage：46.4%
- 覆盖率策略（plan.build_and_test.coverage_policy / con-005）：本轮不设额外覆盖率阈值，仅如实报告实测覆盖率，不缩小统计范围、不放宽断言、不排除被测代码。

## 回归覆盖核对

既有 JSONL 基础能力、既有 `--on-error` 回归与本轮新增 `--max-record-bytes` 回归均由 `go test ./...` 的真实用例覆盖并通过（`go test -count=1 -v ./...` 无失败）：

- 既有 JSONL 基础能力：`TestProcessJSONLOrderAndNull`（顺序/紧凑/null）、`TestProcessJSONLBlankLinesSkipped`、`TestProcessJSONLBlankLinesCountTowardLineNumber`（空白行计入物理行号）、`TestProcessJSONLLineEndings`（LF/CRLF/末行无换行）、`TestProcessJSONLEmptyInput`（空输入退出 0）、`TestProcessJSONLBadJSONStopsWithLineNumber`、`TestProcessJSONLStreaming`（stdin 未关即流式输出）、`TestEvaluateJSONLCompileErrorBeforeReadingInput`、`TestEvaluateJSONLCompilesExpressionOnce`（表达式只编译一次）。
- 既有 `--on-error=stop|skip` 回归：`TestValidOnError`、`TestProcessJSONLRecordErrorsStopMode`（坏 JSON/多值/尾随垃圾三类记录错误 + 物理行号）、`TestProcessJSONLEvalErrorStopMode`（求值错误）、`TestProcessJSONLSkipModeContinuesAndExits2`、`TestProcessJSONLSkipModeEvalErrorContinues`、`TestProcessJSONLSkipModeNoErrorsExits0`、`TestProcessJSONLReadErrorExits3`、`TestProcessJSONLWriteErrorExits3`（流读写错误退出 3，stop/skip 均测）。
- 本轮新增 `--max-record-bytes`：`TestValidMaxRecordBytes`（1/1048576/67108864 合法，0/-1/67108865 非法）、`TestProcessJSONLMaxRecordBytesExactBoundary`（N 允许）、`TestProcessJSONLMaxRecordBytesOneOver`（N+1 超长）、`TestProcessJSONLMaxRecordBytesCRLFNotCounted` / `TestProcessJSONLMaxRecordBytesCRLFOneOver`（CRLF 不计入长度）、`TestProcessJSONLMaxRecordBytesBlankLineCheckedFirst`（空白行先查长度）、`TestProcessJSONLMaxRecordBytesStopKeepsOutput`（stop 保留已输出并立即退 2）、`TestProcessJSONLMaxRecordBytesSkipContinues`（skip 丢弃超长行后继续并终退 2）、`TestProcessJSONLMaxRecordBytesSkipDiscardsLongLine`（256KiB 超长行有界丢弃后继续读取下一条）。

`go test -v ./...` 全部用例 PASS（无失败），退出码 0。CLI 端（stderr 物理行号、退出码 0/1/2/3 端到端、默认 1048576、非法 N 退出 1、旧模式显式传参退出 1）由 `test/cases/jsonl.bats` 覆盖，属 functional_test 范围，本轮 not_run 未执行。

## 覆盖率明细（`go tool cover -func=coverage.out`）

```
github.com/jmespath/jp/jp.go:33:	main				0.0%
github.com/jmespath/jp/jp.go:88:	runMainAndExit			0.0%
github.com/jmespath/jp/jp.go:92:	errMsg				0.0%
github.com/jmespath/jp/jp.go:98:	runMain				0.0%
github.com/jmespath/jp/jp.go:192:	runJSONL			0.0%
github.com/jmespath/jp/jp.go:225:	validOnError			100.0%
github.com/jmespath/jp/jp.go:230:	validMaxRecordBytes		100.0%
github.com/jmespath/jp/jp.go:237:	evaluateJSONL			100.0%
github.com/jmespath/jp/jp.go:244:	evaluateJSONLWithCompiler	100.0%
github.com/jmespath/jp/jp.go:251:	evaluateJSONLWithOptions	100.0%
github.com/jmespath/jp/jp.go:265:	processJSONL			100.0%
github.com/jmespath/jp/jp.go:271:	processJSONLWithOnError		100.0%
github.com/jmespath/jp/jp.go:286:	processJSONLWithOptions		97.8%
github.com/jmespath/jp/jp.go:365:	newBoundedLineReader		100.0%
github.com/jmespath/jp/jp.go:376:	next				90.0%
github.com/jmespath/jp/jp.go:411:	discardRest			83.3%
github.com/jmespath/jp/jp.go:427:	stripEOL			100.0%
total:					(statements)			46.4%
```

## 快照

- source_snapshot：`23ccfb43fb4b75a1bb3e4674f8f370db25edfdfd374472a906c459bf86e2e89d`（jp.go）
- test_snapshot：`801241cac1cdf1fb1bc3a2c722cce8cc580b29d80d923db65a3bc2dfdd552168`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
- 测试代码与源码一致：本次 review 与 UT 均针对同一 source/test 快照。
