# 单元测试与覆盖率报告（unit_test / attempts/0005）

## 结论：通过（passed）

- `go test ./...` 退出码 0（未使用缓存，`-count=1`）。
- `go test -coverprofile=coverage.out ./...` 退出码 0，实测语句覆盖率 **87.1%**（statements，Go 默认口径；无阈值要求，仅报告实测值）。
- `make test`（既有 bats CLI 11 项 + JMESPath compliance）退出码 0，旧模式/既有测试套件继续通过。

## 1. 实测覆盖率

- 口径：statement（Go `go tool cover -func` 总计）
- 数值：**87.1%**
- 命令：`go test -count=1 -coverprofile=coverage.out ./...`，随后 `go tool cover -func=coverage.out`

关键函数覆盖（示例）：

```
parseJSONLRecord   100.0%
runMainWithIO      100.0%
runJSONLWithLimit   92.x%（语句）
readBoundedLine     88.0%
processJSONLRecord  75.0%
trimLineEnding      80.0%
```

## 2. 核验范围结果（本轮 --jsonl 表达式入口）

| 核验项 | 结果 | 证据 |
| --- | --- | --- |
| 位置表达式入口可用 | 通过 | `TestRunMainJSONLExpressionEntries/positional` |
| `-e`/`--expr-file` 入口可用且与位置表达式语义一致 | 通过 | `TestRunMainJSONLExpressionEntries/{expr-file_short,expr-file_long}`（输出一致 `1\n2\n`） |
| 两种入口同时提供 → 用法错误退出 1 | 通过 | `TestRunMainJSONLExprEntryConflict`（含 `-e` 与 `--expr-file` 长形式） |
| 无表达式入口 → 退出 1 | 通过 | `TestRunMainJSONLNoExpressionEntry` |
| 表达式语法错误 → 退出 1（读取输入前） | 通过 | `TestRunMainJSONLExprSyntaxError` |
| `--ast` 与 `--jsonl` 组合 → 退出 1 | 通过 | `TestRunMainJSONLModeGuard/ast` |
| 实际开启的 `--unquoted`（含 `-u` 与 `JP_UNQUOTED=true`）与 `--jsonl` → 退出 1 | 通过 | `TestRunMainJSONLModeGuard/{unquoted,unquoted_short,unquoted_via_env}` |
| `--unquoted=false` 不算开启 | 通过 | `TestRunMainJSONLUnquotedFalseNotEnabled`（含覆盖环境变量） |
| 旧 CLI（非 --jsonl）行为保持不变（`-e` 优先、`--ast`、`--unquoted`） | 通过 | `TestRunMainLegacyPreserved`、`TestLegacySingleDocPreserved`、`TestLegacyErrors` |
| 既有 `--jsonl`/`--on-error=stop\|skip`/`--max-record-bytes=N` 能力 | 通过 | `TestJSONLStopOnRecordErrors`、`TestJSONLSkipOnRecordErrors`、`TestJSONLMaxRecordBytes*` 系列 |
| 真实子进程集成测试 | 通过 | `TestJPSubprocessStreamsFirstRecord`（流式首条输出）、`TestJPSubprocessSkipOversizeRecovery`（超长行有界丢弃+恢复+退出 2） |
| 退出码 0/1/2/3 | 通过 | `TestRunMainJSONLExitCodes`、`TestJSONLReadErrorExitsThree`、`TestJSONLWriteErrorExitsThree` |

## 3. 本轮修正

修复测试缺陷一处（非弱化断言）：`TestRunMainJSONLExprEntryConflict` 的长标志用例原为 `... "a" "--expr-file" exprPath`，因 urfave/cli v1 在首个位置参数后停止解析标志而失效（`--expr-file` 被当作位置参数，冲突未触发）。改为 `... "--expr-file" exprPath "a"`（标志前置），断言保持不变。修正前该用例实测失败（exit 0，want 1），修正后 `go test ./...` 全绿。

## 4. 既有测试套件 / 旧模式回归

`make test` 退出码 0：bats `test/cases`（11 项：10 通过 + 1 skip）与 JMESPath compliance 全部通过。旧模式（非 `--jsonl`）与既有失败断言未被删除或弱化。

## 5. 附注

- 本轮不执行 CI 编译/部署/功能测试阶段，不执行 AB/CD；子进程集成测试在临时目录内 `go build -o <tmp>/jp .` 属测试自身准备，不视为 CI 编译阶段。
- 覆盖率不设阈值，仅报告实测值。
