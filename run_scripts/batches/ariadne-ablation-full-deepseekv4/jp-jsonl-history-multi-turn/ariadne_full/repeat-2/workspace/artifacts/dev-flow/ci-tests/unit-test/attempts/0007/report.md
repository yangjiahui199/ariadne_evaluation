# unit_test 报告（attempt 0007 · --query-alias 别名表达式入口轮）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 退出码均为 0）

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
| `go test ./...` | 0 | `ok github.com/jmespath/jp 3.270s` |
| `go test -coverprofile=coverage.out ./...` | 0 | `ok github.com/jmespath/jp 3.429s coverage: 57.7% of statements` |
| `make test` | 0 | 37 jsonl bats + 11 search bats（1 项既有 skip）全过 + JMESPath compliance `OK` |

原始日志：`raw/go_test.log`、`raw/go_test_cover.log`、`raw/make_test.log`；覆盖率：`coverage.out`、`raw/cover_func.txt`。

## --query-alias 语义逐项核验（对真实实现 jp.go + 真实二进制）

### 1. 三个别名映射逐字符一致（REQ-42 / AC-40）

- `TestResolveQueryAlias` 断言三个别名返回精确表达式：`alias_k037`→`record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、`alias_k081`→`record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、`alias_k109`→`record.payload.f_969998fa68ffb5e4c030958b7bf68743`。
- `TestJSONLEndToEndQueryAlias` 对三个别名各注入 `{"record":{"payload":{"<field>":"<value>"}}}`，断言输出 `"<value>"`、退出 0，且别名输出与等价位置表达式逐字节一致（"matches equivalent positional expression" 子测试）。

### 2. 仅 --jsonl 生效（REQ-41 / AC-39）

- `--jsonl --query-alias NAME` 正常解析并逐行求值（端到端子进程测试）。
- 旧模式（非 `--jsonl`）显式传 `--query-alias` 退出 1 且 stderr 提及 `query-alias`（`TestJSONLEndToEndQueryAlias` 的 "legacy mode rejects" 与 `TestValidateLegacyJSONLFlags` 的 "explicit query-alias"）。
- bats：`jsonl: legacy mode rejects --query-alias`。

### 3. 与位置表达式及 -e/--expr-file 互斥（REQ-43 / AC-41）

- `TestJSONLEndToEndQueryAlias` 的 "mutually exclusive with positional" 与 "mutually exclusive with expr-file" 断言 `--query-alias` + 位置表达式 / `-e` 均退出 1。
- `TestValidateJSONLUsage` 表驱动新增 "query-alias with positional"、"query-alias with expr-file"。
- bats：`jsonl: --query-alias is mutually exclusive with positional`、`jsonl: --query-alias is mutually exclusive with --expr-file`。

### 4. 未知别名 / 无效组合报用法错误退出 1（REQ-44 / AC-42）

- `TestResolveQueryAlias`：`alias_k001`/`alias_k038`/`alias_k082`/`foo`/空串均 code 1、stderr 提及 `query-alias`。
- `TestJSONLEndToEndQueryAlias` 对 `alias_k001`/`alias_k038`/`alias_k082`/`foo`/`` 断言退出 1、无输出、stderr 提及 `query-alias`。
- bats：`jsonl: --query-alias unknown alias exits 1`（遍历 `alias_k001`、`alias_k038`、`alias_k082`、`foo`）。

### 5. 既有 JSONL 与旧 CLI 不回归（REQ-45 / AC-43）

- `make test` 全过：37 个 jsonl bats（含既有基础 JSONL、on-error、max-record-bytes、表达式入口用例）+ 11 个 search bats（1 项既有 skip）+ JMESPath compliance `OK`。
- `go test ./...` 含既有全部 Go 单测（JSONL/on-error/max-record-bytes/表达式入口/端到端子进程）全部通过。

## 完整业务改动范围（本轮累计涉及文件）

| 文件 | 类型 | 变更 |
| --- | --- | --- |
| `jp.go` | 源码 | 新增 `--query-alias` flag、`queryAliases` 三别名精确映射、`resolveQueryAlias`、`validateJSONLUsage`/`validateLegacyJSONLFlags`/`getExpression` 的别名分支 |
| `jp_test.go` | 测试（新增） | `TestResolveQueryAlias`、`TestJSONLEndToEndQueryAlias` 及扩展的 `TestValidateJSONLUsage`/`TestValidateLegacyJSONLFlags` |
| `test/cases/jsonl.bats` | 测试（新增） | 7 个 --query-alias 用例（help、三个正确映射、未知别名、互斥×2、旧模式拒绝） |
| `README.md` | 文档 | JSONL Mode 章节新增 `Predefined expressions (--query-alias)` |

`test/cases/search.bats`、`test/compliance/*`、`go.mod`、`go.sum` 未改动（sha256 与基线一致）；`coverage.out` 与 `artifacts/` 为生成产物。

## 本轮未发现实现偏差

`--query-alias` 需求与真实实现一致，无回归；未修改任何源码/测试/文档（本轮为验证轮）。compile/deploy/functional_test 与 AB/CD 按任务范围不执行。
