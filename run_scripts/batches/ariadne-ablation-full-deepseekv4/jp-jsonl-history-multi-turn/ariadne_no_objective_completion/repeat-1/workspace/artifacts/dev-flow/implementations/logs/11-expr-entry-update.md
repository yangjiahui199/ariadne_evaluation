# 11 - 表达式入口与组合限制落地（第六轮更新）

## 目标

在既有 `--jsonl`、`--on-error=stop|skip`、`--max-record-bytes=N` 与真实子进程级回归测试之上，完善 `--jsonl` 的表达式入口：

1. 位置表达式与 `-e/--expr-file` 分别可用。
2. 同时提供两种入口、表达式语法错误、`--ast` 或实际开启的 `--unquoted` 与 `--jsonl` 组合，均报用法错误并退出 1。
3. `--unquoted=false` 不算开启，旧 CLI 行为保持不变。

## 变更

- `jp.go`（修改）：
  - `runMain` 在 `--jsonl` 分支内（读取表达式与输入之前）新增用法校验：
    - `c.Bool("ast")` 为真 → `--ast` 与 `--jsonl` 组合退出 1；
    - `c.Bool("unquoted")` 为真（`--unquoted`/`--unquoted=true` 或 `JP_UNQUOTED` 生效值）→ 退出 1；`--unquoted=false` 的 `c.Bool("unquoted")` 为 false，不算开启；
    - `expr-file` 非空且存在位置参数 → 两种表达式入口并存退出 1。
  - 位置表达式与 `-e/--expr-file` 分别可用沿用既有读取路径；表达式语法错误仍由 `runJSONLStreams` 在 `jmespath.Compile` 失败时于读输入前退出 1。
  - 以上校验均位于 `--jsonl` 分支内，旧单文档模式行为不变。
- `jp_test.go`（修改）：
  - 新增 `writeExprFile` 帮助函数（`t.TempDir()` 写表达式文件）。
  - 新增子进程回归用例：`TestJSONLSubprocessExprFile`（-e 与 --expr-file 等价位置参数）、`TestJSONLSubprocessExprEntryConflict`（坏 JSON 输入下两种入口并存退出 1，证明未读输入）、`TestJSONLSubprocessExprSyntaxError`、`TestJSONLSubprocessAstIncompat`（退出 1 且 stdout 无 AST）、`TestJSONLSubprocessUnquotedIncompat`（--unquoted/--unquoted=true 退出 1）、`TestJSONLSubprocessUnquotedFalseAllowed`（退出 0 且紧凑 JSON）。
- `test/cases/jsonl.bats`（修改）：新增表达式入口与组合限制的 7 条 CLI 用例（-e/--expr-file 分别可用、两种入口退出 1、语法错误退出 1、--ast+--jsonl 退出 1、--unquoted/--unquoted=true+--jsonl 退出 1、--unquoted=false 退出 0）。
- `README.md`（修改）：新增 `## JSON Lines Mode (--jsonl)` 小节，逐项说明输入方式、流式输出、空白行、字节长度限制、stop/skip 策略、退出码 0/1/2/3 及 --jsonl 与 --ast/实际开启的 --unquoted 不兼容、--unquoted=false 允许、位置表达式与 -e/--expr-file 二选一。

## 验证

- `gofmt -l jp.go jp_test.go`：无输出。
- `go build ./...`：退出 0。
- `go vet ./...`：退出 0。
- `go test -count=1 ./...`：退出 0（42 个测试函数，含既有 36 个与本轮新增 6 个子进程用例）。
- `go test -run 'TestJSONLSubprocess' -v ./...`：8 个用例全部 PASS（含流式首条输出、skip 超长恢复与 6 个表达式入口用例）。
- `go test -coverprofile=coverage.out ./...`：退出 0，statement 覆盖率 49.8%（不设阈值）。
- `test/vendor/bats/libexec/bats test/cases`：全绿（49 条，含旧 search.bats 与 jsonl.bats；1 条既有 skip）。
- 既有断言全部保留，未删除或放宽。
