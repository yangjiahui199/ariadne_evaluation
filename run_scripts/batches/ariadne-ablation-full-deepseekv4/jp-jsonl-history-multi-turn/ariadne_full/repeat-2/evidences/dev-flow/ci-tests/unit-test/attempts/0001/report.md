# unit_test 报告（attempt 0001）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test` 与 `go test -coverprofile` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -coverprofile=coverage.out ./...` → **30.8% of statements**（总语句覆盖率）
- 明细（`go tool cover -func=coverage.out`）：

| 函数 | 覆盖率 |
| --- | --- |
| runJSONLFrom | 100.0% |
| compileExpression | 75.0% |
| processJSONL | 74.2% |
| errMsgTo | 100.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp |
| `go test -count=1 ./...` | 0 | ok github.com/jmespath/jp |
| `go test -coverprofile=coverage.out ./...` | 0 | coverage: 30.8% of statements |
| `go build ./...`（本地，供 bats 使用） | 0 | 生成 ./jp |
| `make test` | 0 | 19 bats 用例全过 + JMESPath compliance 全过 |

## 行为验证覆盖（对应计划 AC-02..AC-08 与任务清单）

- **stdin 与 -f/--filename 输入**：Go 测试 `TestJSONLReaderAndFileSourcesEquivalent`（core 层）一致；bats `jsonl: reads and evaluates records from stdin` 与 `jsonl: reads and evaluates records from file`（CLI 层）通过。
- **按输入顺序输出紧凑 JSON（含 null 行）**：`TestJSONLMultiLineScenarios`（LF 保序、null 行、缺失字段输出 null、去空白）；bats `jsonl: emits null for null input records` 通过。
- **空白行跳过但计入物理行号**：`TestJSONLBadJSONFailsWithLineNumber` 断言错误含 `line 3`（第 2 行为空白）；bats `jsonl: skips blank lines but preserves order` 通过。
- **LF/CRLF/末行无换行**：`TestJSONLMultiLineScenarios` 覆盖 CRLF 与末行无换行；手动 CLI 校验 `-f` CRLF 文件输出 `{"a":1}\nnull`。
- **空输入无输出且退出 0**：`TestJSONLEmptyAndWhitespaceInput`；bats `jsonl: empty input exits 0 with no output` 通过；手动 `printf '' | ./jp --jsonl @` 退出 0 无输出。
- **JMESPath 表达式仅编译一次**：代码仅 `compileExpression` 内一次 `jmespath.Compile`，位于逐行循环外；`TestJSONLInvalidExpressionFailsBeforeReading` 用 `countingReader` 证明非法表达式在读取任何输入前即失败。
- **stdin 仍开启时逐条立即输出**：`TestJSONLStreamsEachRecordImmediately` 用 `io.Pipe` 验证首条结果在后续输入到达前已可读。
- **坏 JSON 报错并以非零状态停止**：`TestJSONLBadJSONFailsWithLineNumber`（退出非零、坏行之后无输出）；bats `jsonl: bad JSON exits non-zero` 通过；手动 `-f` 校验错误含 `(line 3)`、退出码 2。
- **旧模式行为不变**：`make test` 中既有 `search.bats`（11 项）与 JMESPath compliance 全部通过；手动 `printf '{"foo":"bar"}' | ./jp foo` 输出 `"bar"` 与旧行为一致。

## 附：原始覆盖率文件

- `artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out`
- `artifacts/dev-flow/ci-tests/unit-test/attempts/0001/raw/cover_func.txt`
