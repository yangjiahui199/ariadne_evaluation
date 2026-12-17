# 13 - --query-alias 落地（第七轮更新）

## 目标

在既有 `--jsonl`、`--on-error=stop|skip`、`--max-record-bytes=N`、真实子进程级回归测试与表达式入口/组合限制之上，新增 `--query-alias NAME`（仅 `--jsonl`）：

1. 仅支持 `alias_k037`、`alias_k081`、`alias_k109` 三个别名，映射与本会话首条原始消息完全一致：
   - `alias_k037` → `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
   - `alias_k081` → `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
   - `alias_k109` → `record.payload.f_969998fa68ffb5e4c030958b7bf68743`
2. 与位置表达式及 `-e/--expr-file` 互斥。
3. 未知别名或无效组合报用法错误并退出 1；旧模式显式传入亦退出 1。

## 变更

- `jp.go`（修改）：
  - `app.Flags` 新增 `cli.StringFlag{Name: "query-alias"}`。
  - 新增包级 `queryAliases` 映射表，仅含三个别名及其精确 JMESPath 表达式。
  - `runMain` 首个旧模式校验扩展为 `c.IsSet("query-alias")`，旧模式显式传入退出 1。
  - `--jsonl` 分支内：`c.IsSet("query-alias")` 时先校验别名合法（未知别名退出 1），再校验与位置表达式或 `-e/--expr-file` 不并存（并存退出 1）；未传别名时保留原有 `--expr-file` 与位置参数并存校验。
  - 表达式解析：`c.IsSet("query-alias")` 时使用 `queryAliases[...]` 作为表达式，否则沿用 expr-file/位置参数读取路径。
  - 以上校验均位于读取表达式与输入之前。
- `jp_test.go`（修改）：新增 `TestQueryAliasMap`（映射表精确校验）与 4 个子进程用例 `TestJSONLSubprocessQueryAliasMatchesExpression`、`TestJSONLSubprocessQueryAliasUnknown`、`TestJSONLSubprocessQueryAliasConflict`、`TestLegacyQueryAliasRejected`。
- `test/cases/jsonl.bats`（修改）：新增 6 条 `--query-alias` CLI 用例（help、三别名映射、未知别名、与位置表达式冲突、与 -e/--expr-file 冲突、旧模式拒绝）。
- `README.md`（修改）：在 `--jsonl` 小节补充 `--query-alias` 说明。

## 验证

- `gofmt -l jp.go jp_test.go`：无输出。
- `go vet ./...`：退出 0。
- `go build ./...`：退出 0。
- `go test ./...`：退出 0（6.7s）。
- `go test -coverprofile=coverage.out ./...`：退出 0，statement 覆盖率 48.1%（不设阈值；子进程级用例不进入进程内覆盖率统计）。
- `test/vendor/bats/libexec/bats test/cases`：55 条全绿（1 条既有 skip）。
- 既有断言全部保留，未删除或放宽。
