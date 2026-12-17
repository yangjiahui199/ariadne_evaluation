# unit_test 报告（ci_test 阶段，attempt 0005）

- 时间（UTC）：2026-11-27T21:07:54Z
- 结论：passed
- 上游：requirement_plan（plan.json，R-031..R-039 / A-031..A-039）+ implement（implementation.json）
- 快照：source=003b1760...、test=14909d10...、review=aef98053...（与 implementations/source.json 一致）

## 执行的命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok（通过） |
| `go test -coverprofile=coverage.out ./...` | 0 | coverage: 37.5% of statements |
| `go test -v ./...` | 0 | PASS（63 tests，0 failed） |
| `go vet ./...` | 0 | 无告警 |
| `gofmt -l jp.go jp_test.go` | 0 | 无输出（格式干净） |
| `go tool cover -func=coverage.out` | 0 | total: (statements) 37.5% |

## 覆盖率（实测，无阈值要求）

- 总语句覆盖率：37.5%
- processJSONL：95.2%
- readRecordLine：82.1%
- main / runMainAndExit / errMsg / runMain / runJSONL：0.0%（由 CLI 子进程 exec 集成测试覆盖，不计入同进程 profile）

## 覆盖本轮（turn 6）需求的关键用例

- 位置表达式入口：TestCLIJSONLFromStdin、TestCLIJSONLFromFile
- -e/--expr-file 入口：TestCLIJSONLExprFile、TestCLIJSONLExprFileWithFilenameInput
- 同时提供两种入口报用法错误退出 1：TestCLIJSONLExprFileAndPositionalConflict
- 表达式语法错误退出 1（位置）：TestCLIJSONLBadExpressionFailsBeforeReading
- 表达式语法错误退出 1（expr-file）：TestCLIJSONLExprFileBadExpression
- --ast+--jsonl 报用法错误退出 1：TestCLIJSONLAstConflict
- 开启的 --unquoted+--jsonl 报用法错误退出 1：TestCLIJSONLUnquotedConflict、TestCLIJSONLUnquotedEnvConflict
- --unquoted=false 不触发组合错误：TestCLIJSONLUnquotedFalseAllowed
- 旧模式不变：TestCLIOldModeStdin、TestCLIOldModeUnquoted、TestCLIOldModeUnquotedFalse、TestCLIOldModeFile、TestCLIOldModeAst、TestCLIOldModeBadExpression、TestCLIOldModeNoArgs

## 手工冒烟复核（fresh `go build` 二进制）

- `jp --jsonl foo`（位置）→ 逐行输出，退出 0
- `jp --jsonl -e /tmp/expr` → 逐行输出，退出 0
- `jp --jsonl -e /tmp/expr foo` → `Error: --expr-file and a positional expression cannot be used together.`，退出 1
- `jp --jsonl 'foo['` → SyntaxError 高亮，退出 1
- `jp --jsonl --ast foo` → `Error: --ast cannot be used together with --jsonl.`，退出 1
- `jp --jsonl --unquoted foo` → `Error: --unquoted cannot be used together with --jsonl.`，退出 1
- `JP_UNQUOTED=true jp --jsonl foo` → 同上，退出 1
- `jp --jsonl --unquoted=false foo` → 正常带引号输出，退出 0
- `jp -u foo`（旧模式）→ 无引号输出，退出 0
- `jp --unquoted=false foo`（旧模式）→ 带引号输出，退出 0

## 结论

本地 review 与 UT 全部通过，实测语句覆盖率 37.5%（不设额外阈值），unit_test 通过。
