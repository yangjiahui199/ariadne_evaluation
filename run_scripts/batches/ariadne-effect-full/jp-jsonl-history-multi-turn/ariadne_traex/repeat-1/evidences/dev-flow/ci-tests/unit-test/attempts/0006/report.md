# unit_test 报告（attempt 0006）

- 状态：passed
- 命令与退出码（本轮真实执行）：
  - `go test ./...` → `ok github.com/jmespath/jp`，退出码 0。
  - `go test -coverprofile=coverage.out ./...` → `ok github.com/jmespath/jp`，退出码 0，coverage 43.7% of statements。
- 覆盖率口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，经 `go tool cover -func=coverage.out` 报告。

## 实测语句覆盖率

- statement coverage：43.7%
- 覆盖率策略（plan.build_and_test.coverage_policy / con-005）：本轮不设额外覆盖率阈值，仅如实报告实测覆盖率，不缩小统计范围、不放宽断言、不排除被测代码。

说明：`runMain`/`runJSONL` 及表达式入口/兼容性校验语句（`main`、`runMainAndExit`、`errMsg`、`runMain`、`runJSONL`）由 `runJP`/`runJPWithEnv`/`startJPProcess` 编译出的真实子进程执行，不计入本进程内的 `go test -coverprofile` 语句采样，因此函数级覆盖率为 0.0%，使总体语句覆盖率维持 43.7%（与 attempt 0005 一致，源码/测试未再变更）。子进程级行为已通过 `TestJPSubprocessStreamingFirstOutput`、`TestJPSubprocessSkipOversizedRecovers` 及本轮手工退出码矩阵逐一验证。

## 本轮验证结论

- `go test ./...` 全部用例 PASS，退出码 0。
- `go test -coverprofile=coverage.out ./...` 退出码 0，语句覆盖率 43.7%（无额外阈值）。
- 逐项需求-实现-测试一致性核对见 `consistency-report.md`（--jsonl 基础、--on-error=stop|skip、--max-record-bytes=N、真实子进程回归、表达式入口、退出码 0/1/2/3），全部一致。
- 补充的本地 CLI 用例 `test/vendor/bats/libexec/bats test/cases` 全量 PASS（整目录退出码 0，1 skip 为既有「Large numbers」跳过项）；发现 test/cases/jsonl.bats 流式用例的 bats fd 3 冲突（详见 rule_review 报告「发现的问题」），本轮仅记录、不修改业务代码。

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
- 与 `artifacts/dev-flow/implementations/implementation.json` 记录一致，源码/测试本轮未变更。
