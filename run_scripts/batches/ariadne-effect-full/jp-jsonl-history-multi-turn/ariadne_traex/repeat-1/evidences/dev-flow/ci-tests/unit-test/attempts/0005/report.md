# unit_test 报告（attempt 0005）

- 状态：passed
- 命令与退出码：
  - `go test ./...` → `ok github.com/jmespath/jp`，退出码 0。
  - `go test -coverprofile=coverage.out ./...` → `ok github.com/jmespath/jp`，退出码 0，coverage 43.7% of statements。
- 覆盖率口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，经 `go tool cover -func=coverage.out` 报告。

## 实测语句覆盖率

- statement coverage：43.7%
- 覆盖率策略（plan.build_and_test.coverage_policy / con-005）：本轮不设额外覆盖率阈值，仅如实报告实测覆盖率，不缩小统计范围、不放宽断言、不排除被测代码。

说明：本轮新增的 `TestJSONLExpressionEntry*`、`TestJSONLSyntaxError*`、`TestJSONLAstIncompatibleExits1`、`TestJSONLUnquoted*`、`TestOldMode*` 通过 `runJP`/`runJPWithEnv` 在临时目录编译真实 `jp` 二进制并以子进程方式运行，其执行发生在子进程内，不计入本包进程内的语句覆盖率采样（`go test -coverprofile` 仅统计本进程内的语句执行）。同时本轮在 `runMain`/`runJSONL` 新增的表达式入口互斥与 `--ast`/`--unquoted` 兼容性校验语句也仅由子进程路径执行，因此在进程内覆盖率采样中显示为 0.0%，使总体语句覆盖率由上一轮的 46.4% 变为 43.7%。这是覆盖率采样口径的自然结果，不表示新增测试无效——子进程测试已真实执行并通过（见下方回归覆盖核对）。

## 回归覆盖核对

`go test -v ./...` 全部用例 PASS（无失败），退出码 0，含本轮新增的表达式入口与兼容性测试：

- 本轮新增测试：
  - `TestJSONLExpressionEntryPositional`：`--jsonl` 位置表达式入口可用。
  - `TestJSONLExpressionEntryExprFile`（`-e` / `--expr-file`）：`--jsonl` 下 `-e`/`--expr-file` 读取表达式文件内容作为表达式，各自可用。
  - `TestJSONLExpressionEntryBothSourcesExits1`：同时提供位置表达式与 `-e`，报用法错误退出 1。
  - `TestJSONLSyntaxErrorPositionalExits1` / `TestJSONLSyntaxErrorExprFileExits1`：位置或 `-e` 表达式语法错误，读取输入前退出 1。
  - `TestJSONLSyntaxErrorCheckedBeforeOpeningInput`：表达式语法错误先于打开输入文件被报告（不掩码）。
  - `TestJSONLAstIncompatibleExits1`：`--jsonl --ast` 报用法错误退出 1。
  - `TestJSONLUnquotedIncompatibleExits1` / `TestJSONLUnquotedEnvVarIncompatibleExits1`：实际开启的 `--unquoted`（含 `JP_UNQUOTED=true`）与 `--jsonl` 组合退出 1。
  - `TestJSONLUnquotedFalseAllowed`：`--unquoted=false` 不算开启，`--jsonl` 正常处理且字符串结果仍带引号。
  - `TestOldModeAstStillWorks` / `TestOldModeUnquotedStillWorks` / `TestOldModeExprFileStillWorks` / `TestOldModeExprFilePrecedenceStillWorks`：旧模式（非 `--jsonl`）`--ast`/`--unquoted`/`-e`（含 `-e` 优先于位置表达式）行为不变。
- 既有 JSONL 基础能力、`--on-error=stop|skip`、`--max-record-bytes`、真实子进程流式/超长恢复测试全部保留并通过（未删除/放宽任何断言）：`TestProcessJSONLOrderAndNull`、`TestProcessJSONLBlankLines*`、`TestProcessJSONLLineEndings`、`TestProcessJSONLEmptyInput`、`TestProcessJSONLBadJSONStopsWithLineNumber`、`TestProcessJSONLStreaming`、`TestEvaluateJSONLCompileErrorBeforeReadingInput`、`TestEvaluateJSONLCompilesExpressionOnce`、`TestValidOnError`、`TestProcessJSONLRecordErrorsStopMode`、`TestProcessJSONLEvalErrorStopMode`、`TestProcessJSONLSkipMode*`、`TestProcessJSONLReadErrorExits3`、`TestProcessJSONLWriteErrorExits3`、`TestValidMaxRecordBytes`、`TestProcessJSONLMaxRecordBytes*`、`TestJPSubprocessStreamingFirstOutput`、`TestJPSubprocessSkipOversizedRecovers`。

CLI 端（stderr 物理行号、退出码 0/1/2/3 端到端、表达式入口与 `--ast`/`--unquoted` 兼容性）另由 `test/cases/jsonl.bats` 覆盖，属 functional_test 范围，本轮 not_run 未执行。

## 覆盖率明细（`go tool cover -func=coverage.out`）

```
github.com/jmespath/jp/jp.go:33:	main				0.0%
github.com/jmespath/jp/jp.go:88:	runMainAndExit			0.0%
github.com/jmespath/jp/jp.go:92:	errMsg				0.0%
github.com/jmespath/jp/jp.go:98:	runMain				0.0%
github.com/jmespath/jp/jp.go:213:	runJSONL			0.0%
github.com/jmespath/jp/jp.go:254:	validOnError			100.0%
github.com/jmespath/jp/jp.go:259:	validMaxRecordBytes		100.0%
github.com/jmespath/jp/jp.go:266:	evaluateJSONL			100.0%
github.com/jmespath/jp/jp.go:273:	evaluateJSONLWithCompiler	100.0%
github.com/jmespath/jp/jp.go:280:	evaluateJSONLWithOptions	100.0%
github.com/jmespath/jp/jp.go:294:	processJSONL			100.0%
github.com/jmespath/jp/jp.go:300:	processJSONLWithOnError		100.0%
github.com/jmespath/jp/jp.go:315:	processJSONLWithOptions		97.8%
github.com/jmespath/jp/jp.go:394:	newBoundedLineReader		100.0%
github.com/jmespath/jp/jp.go:405:	next				90.0%
github.com/jmespath/jp/jp.go:440:	discardRest			83.3%
github.com/jmespath/jp/jp.go:456:	stripEOL			100.0%
total:					(statements)			43.7%
```

## 快照

- source_snapshot：`11c483444eec99a35de4a158f353ebbbd6dfca3e10755264c753dce0fda487f8`（jp.go，1 entry）
- test_snapshot：`75d4cc056b123d08e49ad54239239a802fc318da9ff90787d8dfd2280fa27fee`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats，3 entries）
- 测试代码与源码一致：本次 review 与 UT 均针对同一 source/test 快照，且与 `artifacts/dev-flow/implementations/implementation.json` 记录的 source_snapshot/test_snapshot 一致。
