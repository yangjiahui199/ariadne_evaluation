# unit_test 报告（attempt 0002）

- 状态：passed
- 命令与退出码：
  - `go test ./...` → `ok github.com/jmespath/jp`，退出码 0。
  - `go test -coverprofile=coverage.out ./...` → `ok github.com/jmespath/jp`，退出码 0，coverage 35.2% of statements。
- 覆盖率口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，经 `go tool cover -func=coverage.out` 报告。

## 实测语句覆盖率

- statement coverage：35.2%
- 覆盖率策略（plan.build_and_test.coverage_policy / con-005）：本轮不设额外覆盖率阈值，仅如实报告实测覆盖率，不缩小统计范围、不放宽断言、不排除被测代码。

## 回归覆盖核对

既有 JSONL 回归（REQ-7 及既有能力）与本轮新增 `--on-error` 回归均由 `go test ./...` 的真实用例覆盖并通过：

- stdin/-f/--filename 逐行读取、顺序紧凑输出含 null：`TestProcessJSONLOrderAndNull`、`TestProcessJSONLBlankLinesSkipped`（CLI 端由 `test/cases/jsonl.bats` 覆盖，本轮功能测试 not_run 未执行）。
- 空白行跳过计入物理行号：`TestProcessJSONLBlankLinesCountTowardLineNumber`。
- LF/CRLF/末行无换行：`TestProcessJSONLLineEndings`。
- 空输入退出 0：`TestProcessJSONLEmptyInput`。
- JMESPath 单次编译：`TestEvaluateJSONLCompilesExpressionOnce`。
- stdin 流式即时输出：`TestProcessJSONLStreaming`。
- 旧模式保留：`runMain` 旧单文档分支未改动（CLI 端由 `test/cases/search.bats` / jsonl.bats 旧模式用例覆盖，本轮未执行 bats）。
- 本轮新增 `--on-error`：`TestValidOnError`（合法/非法值）、`TestProcessJSONLRecordErrorsStopMode`（坏 JSON/多值/尾随垃圾三类记录错误 + 物理行号）、`TestProcessJSONLEvalErrorStopMode`（求值错误 + 物理行号）、`TestProcessJSONLSkipModeContinuesAndExits2`、`TestProcessJSONLSkipModeEvalErrorContinues`、`TestProcessJSONLSkipModeNoErrorsExits0`、`TestProcessJSONLReadErrorExits3`、`TestProcessJSONLWriteErrorExits3`（流读写错误退出 3，stop/skip 均测）。

`go test -v ./...` 全部用例 PASS（无失败），退出码 0。非法选项值退出 1 与 CLI 端 stderr 物理行号/退出码 0/1/2/3 的端到端行为由 `test/cases/jsonl.bats` 覆盖，属 functional_test 范围，本轮 not_run 未执行。

## 覆盖率明细（`go tool cover -func=coverage.out`）

```
github.com/jmespath/jp/jp.go:23:  main                     0.0%
github.com/jmespath/jp/jp.go:67:  runMainAndExit           0.0%
github.com/jmespath/jp/jp.go:71:  errMsg                   0.0%
github.com/jmespath/jp/jp.go:77:  runMain                  0.0%
github.com/jmespath/jp/jp.go:159: runJSONL                 0.0%
github.com/jmespath/jp/jp.go:188: validOnError             100.0%
github.com/jmespath/jp/jp.go:196: evaluateJSONL            100.0%
github.com/jmespath/jp/jp.go:203: evaluateJSONLWithCompiler 100.0%
github.com/jmespath/jp/jp.go:210: evaluateJSONLWithOptions 100.0%
github.com/jmespath/jp/jp.go:223: processJSONL             100.0%
github.com/jmespath/jp/jp.go:240: processJSONLWithOnError  97.3%
total:                          (statements)               35.2%
```

## 快照

- source_snapshot：`90faebfe4c8af7434e73f7fc023400704c52c3c27aa1e7a17904d6aa87ef11ba`（jp.go）
- test_snapshot：`1d1a7d5d0dda8caf03a6b4462d0a58ba3dc9d45d8233117adc4c752386cd2285`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
- 测试代码与源码一致：本次 review 与 UT 均针对同一 source/test 快照。
