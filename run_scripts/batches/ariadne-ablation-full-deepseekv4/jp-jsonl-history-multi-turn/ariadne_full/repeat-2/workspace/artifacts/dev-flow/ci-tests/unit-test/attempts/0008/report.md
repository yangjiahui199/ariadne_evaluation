# unit_test 报告（attempt 0008 · 完整 CI 轮）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test ./...`、`go test -coverprofile=coverage.out ./...`、`make build`、`make test` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -coverprofile=coverage.out ./...` → **57.7% of statements**（总语句覆盖率，本轮无额外阈值要求）
- `go tool cover -func=coverage.out` 总行：`total: (statements) 57.7%`

| 函数 | 覆盖率 |
| --- | --- |
| errMsgTo | 100.0% |
| validateOnError | 100.0% |
| validateLegacyJSONLFlags | 100.0% |
| validateMaxRecordBytes | 100.0% |
| validateJSONLUsage | 100.0% |
| resolveQueryAlias | 100.0% |
| runJSONLFrom | 100.0% |
| processJSONL | 81.5% |
| readRecordLine | 100.0% |
| appendBounded | 100.0% |
| trimLineTerminator | 100.0% |
| decodeLine | 100.0% |
| writeResult | 85.7% |
| compileExpression | 75.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码（本轮真实输出）

| 命令 | 退出码 | 输出摘要 |
| --- | --- | --- |
| `go test ./...` | 0 | `ok github.com/jmespath/jp 2.919s` |
| `go test -coverprofile=coverage.out ./...` | 0 | `ok github.com/jmespath/jp 2.834s coverage: 57.7% of statements` |
| `make build`（`go build ./...`） | 0 | `go build ./...` |
| `go build -o jp .`（重建测试用二进制） | 0 | 生成 `./jp`（5,801,687 字节） |
| `make test` | 0 | 37 jsonl bats + 11 search bats（1 项既有 skip）全过 + JMESPath compliance `OK` |

原始日志：`raw/go_test.log`、`raw/go_test_cover.log`、`raw/make_test.log`、`raw/cover_func.txt`；覆盖率：`coverage.out`。`make build` 与重建二进制的原始输出在 `compile/attempts/0001/raw_local_build.log`、`raw_jp_build.log`。

## 回归核验（真实二进制）

`make test` 全过：37 个 `jsonl` bats（基础 JSONL、on-error stop/skip、max-record-bytes 边界/CRLF/空白行/超长恢复、表达式入口/互斥、--ast/--unquoted 用法错误、--query-alias 正确映射/未知别名/互斥/旧模式拒绝）+ 11 个 `search` bats（1 项既有 skip）+ JMESPath compliance 全部通过。旧模式（非 `--jsonl`）既有用例全过，无回归。

`go test ./...` 含既有全部 Go 单测（JSONL/on-error/max-record-bytes/表达式入口/端到端子进程/--query-alias）全部通过。

## 本轮未修改任何源码/测试/文档

本轮为对最新 JP 候选的完整 CI 验证轮，未对 `jp.go`/`jp_test.go`/`test/cases/jsonl.bats`/`README.md` 做任何改动；仅重建了 `./jp` 二进制（构建产物，属 review 排除范围）以确认真实测试针对当前源码。
