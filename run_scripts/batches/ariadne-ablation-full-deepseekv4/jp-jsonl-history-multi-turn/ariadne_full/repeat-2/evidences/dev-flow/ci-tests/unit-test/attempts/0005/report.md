# unit_test 报告（attempt 0005）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -coverprofile=coverage.out ./...` → **55.3% of statements**（总语句覆盖率，本轮无额外阈值要求）
- 明细（`go tool cover -func=coverage.out`）：

| 函数 | 覆盖率 |
| --- | --- |
| errMsgTo | 100.0% |
| validateOnError | 100.0% |
| validateLegacyJSONLFlags | 100.0% |
| validateMaxRecordBytes | 100.0% |
| validateJSONLUsage | 100.0% |
| runJSONLFrom | 100.0% |
| processJSONL | 81.5% |
| readRecordLine | 100.0% |
| appendBounded | 100.0% |
| trimLineTerminator | 100.0% |
| decodeLine | 100.0% |
| writeResult | 85.7% |
| compileExpression | 75.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp |
| `go test -coverprofile=coverage.out ./...` | 0 | coverage: 55.3% of statements |
| `go test -count=1 -run 'TestValidateJSONLUsage\|TestJSONLEndToEndExpressionEntries\|TestJSONLEndToEndSyntaxErrorExitsOne\|TestJSONLEndToEndJSONLUsageErrors' -v ./...` | 0 | 表达式入口与用法错误校验相关用例全部 PASS |
| `go test -count=1 -run TestJSONLEndToEnd -v ./...` | 0 | 5 个端到端用例均 PASS |
| `go build ./...`（本地，供 bats 使用） | 0 | 生成 ./jp |
| `go vet ./...` | 0 | 无告警 |
| `make test` | 0 | 40 bats 用例（29 jsonl + 11 search，其中 1 项既有 skip）全过 + JMESPath compliance 全过 |

## 表达式入口与用法错误校验（REQ-32..REQ-38 / AC-29..AC-34）

- **位置表达式入口可用**（REQ-32 / AC-29）：`TestJSONLEndToEndExpressionEntries` 位置入口 `jp --jsonl foo` 输出 `"bar"`、退出 0；bats 用例 `jsonl: reads and evaluates records from stdin` 通过。
- **-e/--expr-file 入口可用**（REQ-33 / AC-30）：`TestJSONLEndToEndExpressionEntries` 的 `-e` 入口输出 `"baz"`、退出 0；bats 用例 `jsonl: reads expression from --expr-file` 通过。
- **两种入口互斥**（REQ-34 / AC-31）：`TestValidateJSONLUsage/both_expression_entries`（返回 1）、`TestJSONLEndToEndExpressionEntries`（`--jsonl -e <file> <pos>` 退出 1、stderr 含 expr-file、无输出）、bats `jsonl: positional expression and --expr-file are mutually exclusive` 全部通过。
- **JMESPath 语法错误退出 1**（REQ-35 / AC-32）：`TestJSONLEndToEndSyntaxErrorExitsOne` 在 `--jsonl` 与旧模式均断言退出 1、无输出、stderr 非空；`TestJSONLInvalidExpressionFailsBeforeReading` 断言非法表达式在读取任何输入前失败；bats `jsonl: JMESPath syntax error exits 1 before reading input` 通过。
- **--ast + --jsonl 用法错误**（REQ-36 / AC-33）：`TestJSONLEndToEndJSONLUsageErrors`（退出 1、stderr 含 `--ast`）；bats `jsonl: --ast is rejected with --jsonl` 通过；旧模式 `--ast` 仍打印 AST 退出 0。
- **实际开启的 --unquoted + --jsonl 用法错误**（REQ-37 / AC-34）：`-u` 与 `JP_UNQUOTED=true` 两种使能方式均退出 1、stderr 含 `--unquoted`（`TestJSONLEndToEndJSONLUsageErrors`）；bats `jsonl: --unquoted is rejected with --jsonl` 与 `jsonl: JP_UNQUOTED with --jsonl is rejected` 通过。
- **--unquoted=false 不算开启**（REQ-37 / AC-34）：`TestValidateJSONLUsage/unquoted_false_is_fine`（返回 0）；`TestJSONLEndToEndJSONLUsageErrors`（`--jsonl --unquoted=false @` 退出 0、输出 `{"a":1}\n`）；bats `jsonl: --unquoted=false is allowed with --jsonl` 通过。

## 旧模式行为不变（REQ-38 / AC-35）

- `TestJSONLEndToEndExpressionEntries` legacy 分支：旧模式同时提供 `-e` 与位置表达式时 expr-file 优先、退出 0（与现状一致）。
- `TestJSONLEndToEndSyntaxErrorExitsOne` legacy 分支：旧模式语法错误退出 1、无输出。
- `TestJSONLEndToEndJSONLUsageErrors` legacy 分支：旧模式 `--ast` 退出 0 且输出含 `ASTField`。
- `make test` 中既有 `search.bats`（11 项，1 项既有 skip）与 JMESPath compliance 全部通过。

## 既有回归与端到端（REQ-24..REQ-31 及既有用例）

- 既有 JSONL 基础能力、--on-error stop/skip、--max-record-bytes 边界/CRLF/空白行/超长行恢复、流式读写错误退出 3、无错误退出 0 等全部既有 Go 单测通过。
- `TestJSONLEndToEndStreamsBeforeStdinClose`、`TestJSONLEndToEndSkipOverlongLineRecovers` 通过（真实 JP 子进程，流式输出不依赖关闭 stdin、skip 超长行后恢复、物理行号正确、退出 2）。
- 未删除或弱化任何既有失败断言：`git diff` 显示 `jp.go`/`README.md` 仅有新增/迁移，`jp_test.go` 与 `test/cases/jsonl.bats` 为新增文件，`test/cases/search.bats` 与 `test/compliance/*` 的 sha256 与基线一致。
- 不使用参考别名表（REQ-14）：`grep -rn 'alias_k' jp.go jp_test.go test/ README.md` 无命中。

## 附：原始覆盖率文件

- `artifacts/dev-flow/ci-tests/unit-test/attempts/0005/coverage.out`
- `artifacts/dev-flow/ci-tests/unit-test/attempts/0005/raw/cover_func.txt`
