# unit_test 报告（ci_test 阶段，attempt 0001）

- 时间（UTC）：2026-11-27T19:39:12Z
- 结论：passed
- 源码快照：`d6ec60e3abdc92a52cefac94ed33396ecc77936ce719eee90462ce2540cbed3b`（jp.go）
- 测试快照：`2b89ac7094d2d940bd83034ac205d0fbd139fcf76e96d327b333eaa7ab023c8f`（jp_test.go）

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok  github.com/jmespath/jp  0.508s |
| `go test -coverprofile=coverage.out ./...` | 0 | ok  github.com/jmespath/jp  0.502s  coverage: 24.1% of statements |
| `go test -v ./...` | 0 | PASS（23 个测试） |
| `go vet ./...` | 0 | 无告警 |
| `gofmt -l jp.go jp_test.go` | 0（无输出） | 格式干净 |

## 测试清单（23 个，全部通过）

JSONL 核心单元测试（processJSONL 内存直测）：MultipleRecordsInOrder、NullResult、BlankLinesSkipped、BlankLinesCountedForErrors、CRLF、NoTrailingNewline、EmptyInput、LongLine、WhitespaceInsideRecordIsNotBlank。

CLI 集成测试：JSONLFromStdin、JSONLFromFile、JSONLBadJSONStopsWithLineNumber、JSONLEmptyInput、JSONLBadExpressionFailsBeforeReading、JSONLStreamsFromStdin（stdin 保持打开时首行立即流式输出）。

旧模式回归：OldModeStdin、OldModeUnquoted、OldModeFile、OldModeAst、OldModeBadExpression、OldModeNoArgs、HelpShowsJSONL、Version。

（完整逐条 PASS 输出见同目录 go-test-v.log。）

## 覆盖率（无额外阈值）

`go tool cover -func=coverage.out`：

```
github.com/jmespath/jp/jp.go:148: runJSONL      0.0%
github.com/jmespath/jp/jp.go:179: processJSONL  83.9%
total:                            (statements)  24.1%
```

说明：`main`/`runMain`/`runJSONL` 等 CLI 入口通过子进程 exec 集成测试覆盖，不计入同进程 profile；本轮核心新增逻辑 `processJSONL` 函数级覆盖 83.9%。总语句覆盖率实测 **24.1%**，按要求仅报告实测值，无阈值判定。

## 结论

unit_test 通过，退出码 0，实测覆盖率 24.1%（语句口径）。
