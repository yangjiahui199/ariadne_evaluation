# unit_test 报告（ci_test 阶段，attempt 0002）

- 时间（UTC）：2026-11-27T19:58:08Z
- 结论：passed
- 源码快照：`cd8974c834520b1791ed6157e75971a91e65083cb99b9bdfc505ab06fb3acbc1`（jp.go，turn 3：--on-error）
- 测试快照：`e37869520edc89dcbc08741a62da96b63e61dbfa0131b967e3a0eb23ecdd2dfe`（jp_test.go）

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok  github.com/jmespath/jp  0.533s |
| `go test -coverprofile=coverage.out ./...` | 0 | ok  github.com/jmespath/jp  0.469s  coverage: 30.3% of statements |
| `go test -v ./...` | 0 | PASS（37 个测试） |
| `go vet ./...` | 0 | 无告警 |
| `gofmt -l jp.go jp_test.go` | 0（无输出） | 格式干净 |

## 测试清单（37 个，全部通过）

JSONL 核心单元测试（processJSONL 内存直测，9 个）：MultipleRecordsInOrder、NullResult、BlankLinesSkipped、BlankLinesCountedForErrors、CRLF、NoTrailingNewline、EmptyInput、LongLine、WhitespaceInsideRecordIsNotBlank。

on-error 策略单元测试（8 个）：StopKeepsOutputAndStops、SkipContinuesAndReturns2、SkipWithoutErrorsReturns0、MultipleValuesOnOneLineReportsLine、TrailingGarbageReportsLine、EvaluationErrorReportsLineAndIsRecordError、StreamReadErrorReturns3、StreamWriteErrorReturns3。

CLI 集成测试（12 个）：JSONLFromStdin、JSONLFromFile、JSONLBadJSONStopsWithLineNumber、JSONLOnErrorSkipContinues、JSONLOnErrorStopIsDefault、JSONLOnErrorStopKeepsOutput、JSONLOnErrorInvalidValue、JSONLOnErrorEvaluationErrorLineNumber、JSONLOnErrorTrailingGarbageLineNumber、JSONLEmptyInput、JSONLBadExpressionFailsBeforeReading、JSONLStreamsFromStdin。

旧模式回归（8 个）：OldModeStdin、OldModeUnquoted、OldModeFile、OldModeAst、OldModeBadExpression、OldModeNoArgs、HelpShowsJSONL、Version。

（完整逐条 PASS 输出见同目录 go-test-v.log。）

## 覆盖率（无额外阈值）

`go tool cover -func=coverage.out`：

```
github.com/jmespath/jp/jp.go:18:	main		0.0%
github.com/jmespath/jp/jp.go:62:	runMainAndExit	0.0%
github.com/jmespath/jp/jp.go:66:	errMsg		0.0%
github.com/jmespath/jp/jp.go:72:	runMain		0.0%
github.com/jmespath/jp/jp.go:157:	runJSONL	0.0%
github.com/jmespath/jp/jp.go:194:	processJSONL	94.7%
total:					(statements)	30.3%
```

说明：`main`/`runMainAndExit`/`errMsg`/`runMain`/`runJSONL` 等 CLI 入口通过子进程 exec 集成测试覆盖，不计入同进程 profile；本轮核心新增逻辑 `processJSONL` 函数级覆盖 94.7%。总语句覆盖率实测 **30.3%**，按要求仅报告实测值，无阈值判定。

## 结论

unit_test 通过，退出码 0，实测覆盖率 30.3%（语句口径）。
