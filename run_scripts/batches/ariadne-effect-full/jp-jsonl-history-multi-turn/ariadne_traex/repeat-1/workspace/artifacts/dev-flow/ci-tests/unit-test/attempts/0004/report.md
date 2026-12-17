# unit_test 报告（attempt 0004）

- 状态：passed
- 命令与退出码：
  - `go test ./...` → `ok github.com/jmespath/jp`，退出码 0。
  - `go test -coverprofile=coverage.out ./...` → `ok github.com/jmespath/jp`，退出码 0，coverage 46.4% of statements。
- 覆盖率口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，经 `go tool cover -func=coverage.out` 报告。

## 实测语句覆盖率

- statement coverage：46.4%
- 覆盖率策略（plan.build_and_test.coverage_policy / con-005）：本轮不设额外覆盖率阈值，仅如实报告实测覆盖率，不缩小统计范围、不放宽断言、不排除被测代码。

说明：本轮新增的 `TestJPSubprocessStreamingFirstOutput` 与 `TestJPSubprocessSkipOversizedRecovers` 通过在临时目录编译真实 `jp` 二进制并以子进程方式运行，其执行发生在子进程内，不计入本包进程内的语句覆盖率采样（`go test -coverprofile` 仅统计本进程内的语句执行）。因此语句覆盖率维持 46.4%，与上一轮一致；这是覆盖率采样口径的自然结果，不表示新增测试无效——子进程测试已真实执行并通过（见下方回归覆盖核对）。

## 回归覆盖核对

`go test -v ./...` 全部用例 PASS（无失败），退出码 0，含本轮新增的两条真实子进程测试：

- 本轮新增真实子进程测试：
  - `TestJPSubprocessStreamingFirstOutput`：临时目录编译并启动 `jp --jsonl a` 子进程，写入第一条完整记录 `{"a":1}\n` 后保持 stdin 打开（不 EOF），在超时时间内从 stdout 读到 `1\n`；随后关闭 stdin、Wait 退出 0，并确认无额外 stdout/stderr 输出。
  - `TestJPSubprocessSkipOversizedRecovers`：启动 `jp --jsonl --on-error=skip --max-record-bytes=16 a` 子进程，先写入超过 16 字节的超长行再写入正常记录 `{"a":3}\n` 后关闭 stdin；验证 stdout 仅输出 `3\n`（超长行不产生输出）、stderr 含超长行物理行号 line 1、Wait 退出码为 2。
- 既有 JSONL 基础能力、`--on-error=stop|skip`、`--max-record-bytes` 的 Go 单元测试全部保留并通过（未删除/放宽任何断言）：`TestProcessJSONLOrderAndNull`、`TestProcessJSONLBlankLines*`、`TestProcessJSONLLineEndings`、`TestProcessJSONLEmptyInput`、`TestProcessJSONLBadJSONStopsWithLineNumber`、`TestProcessJSONLStreaming`、`TestEvaluateJSONLCompileErrorBeforeReadingInput`、`TestEvaluateJSONLCompilesExpressionOnce`、`TestValidOnError`、`TestProcessJSONLRecordErrorsStopMode`、`TestProcessJSONLEvalErrorStopMode`、`TestProcessJSONLSkipMode*`、`TestProcessJSONLReadErrorExits3`、`TestProcessJSONLWriteErrorExits3`、`TestValidMaxRecordBytes`、`TestProcessJSONLMaxRecordBytes*`。

CLI 端（stderr 物理行号、退出码 0/1/2/3 端到端、默认 1048576、非法 N 退出 1、旧模式显式传参退出 1）由 `test/cases/jsonl.bats` 覆盖，属 functional_test 范围，本轮 not_run 未执行。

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

- source_snapshot：`23ccfb43fb4b75a1bb3e4674f8f370db25edfdfd374472a906c459bf86e2e89d`（jp.go，本轮未变）
- test_snapshot：`7f4fca41f81879f43d3646cb964660a84e4bdb679a03833d4529be016d5f19d4`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
- 测试代码与源码一致：本次 review 与 UT 均针对同一 source/test 快照。
