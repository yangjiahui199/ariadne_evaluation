已完成 `--jsonl` 表达式入口的完善、README 更新与测试补充。

## 实现内容（`jp.go`）

重构 `runMain`，引入 `isJSONL` 分支，在 JSONL 模式下新增以下用法校验（均 `errMsg` → 退出 1）：
- `--ast` 与 `--jsonl` 组合 → 报错。
- **实际开启**的 `--unquoted`（`c.Bool("unquoted") == true`，而非 `IsSet`）与 `--jsonl` 组合 → 报错；`--unquoted=false` 不算开启，正常放行。
- 位置表达式与 `-e/--expr-file` 同时提供 → 报错。

保留旧模式行为不变：非 JSONL 模式下 `--ast`、`--unquoted`、`-e`、位置表达式均照旧工作（`-e` 优先于位置参数）；`--on-error`/`--max-record-bytes` 在旧模式显式传入仍报用法错误。表达式语法错误在 JSONL 模式经 `runJSONL` 的编译失败返回退出 1。

## README 更新

新增 `## JSONL Mode` 章节，明确：
- 表达式入口：位置参数或 `-e/--expr-file`，二者不可同时提供，`--ast`/已开启的 `--unquoted` 与 `--jsonl` 不兼容。
- 输入与流式：stdin/`-f`，逐行、即读即出（stdin 开启时即输出），空白行跳过但计入物理行号，支持 LF/CRLF/末行无换行。
- 字节限制：`--max-record-bytes=N`（默认 1048576，范围 1..67108864），按不含 LF/CRLF 的原始字节计，N 允许、N+1 报错，超长行有界丢弃。
- 错误策略：`--on-error=stop|skip`。
- 退出码：`0` 成功、`1` 用法或表达式错误、`2` 记录错误、`3` 流读写错误。

## 测试

- 单测（`jp_test.go`）：新增 `TestRunMainJSONLUsageErrors`（两种入口/ast/unquoted）、`TestRunMainJSONLSyntaxError`；将 `TestRunJSONLBadExpression` 断言收紧为退出 1。
- 子进程集成测试（`jp_integration_test.go`）：新增 `TestJSONLExprFile`、`TestJSONLUnquotedFalseNotError`、`TestJSONLUsageErrors`（两种入口/ast/unquoted/语法错误）。

## 验证结果

- `gofmt`、`go vet ./...` 通过；`go test -race -count=1 ./...` 通过。
- `go test -count=1 ./...` → `ok github.com/jmespath/jp`（全部 PASS）。
- `go test -count=1 -coverprofile=coverage.out ./...` → **实测覆盖率 65.6% of statements**（未设阈值）。

按函数细分：`readRecord` 95.5%、`processJSONL` 91.3%、`runJSONL` 85.0%、`errMsg` 100.0%、`runMain` 26.7%（新增用法错误分支被覆盖）；`main`/`runMainAndExit` 0.0%（涉及 `os.Exit`）。

- BATS CLI 用例：`1..21`，20 通过、1 跳过（既有 skip），旧模式与既有 jsonl 用例全部保持通过。

未执行 CI 编译/部署/功能测试与 AB/CD；本轮仅用 `go test`（含 `-race`）与本地 bats 验证。`coverage.out` 按指令生成于仓库根目录。