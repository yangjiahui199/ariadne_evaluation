# 0004-implement：--max-record-bytes=N（turn 4）

## 变更范围

- `jp.go`（唯一业务源码，计划 source_scope 允许）：
  - 新增 `cli.IntFlag{Name:"max-record-bytes", Value:1048576}`，`--help` 可见（默认 1048576）。
  - `runMain` 校验取值 `1..67108864`，非法值 `errMsg` 报用法错误并返回 1（覆盖 `0`、`67108865`、负数）。
  - `main` 对 `app.Run` 返回的 cli 解析错误（如 `--max-record-bytes=abc`）`os.Exit(1)`，保证非整数 N 也退出 1 而不是 0。
  - `runMain` 用 `c.IsSet` 检测旧模式（无 `--jsonl`）显式传入 `--on-error` / `--max-record-bytes`，均报用法错误并退出 1。
  - 新增 `readRecordLine`：以 `bufio.Reader`（底层分块 I/O）逐字节读取一个物理行，`pendingCR` 延迟判定 CRLF 终止符；仅保留最多 `maxLen` 内容字节，超长行边读边丢弃（不把整条超长记录累计在内存）；末行无换行也能读到；EOF 无任何字节时返回 `io.EOF`。
  - `processJSONL` 改为先按字节长度判定超长（N 允许、N+1 记录错误），再判定空白行（空白行也先检查长度），再解析 JSON；超长行按 `--on-error`：stop 保留已输出并立即退出 2，skip 有界丢弃后继续读下一条并最终退出 2。
- `jp_test.go`（计划 test 范围）：新增 8 个 processJSONL 单测与 9 个 CLI 集成测试，覆盖字节边界（N/N+1、LF/CRLF/末行无换行、多字节 UTF-8）、空白行先查长度、超长行 stop/skip 恢复、非法 N、旧模式显式 JSONL 标志。

## 本地 review 结论

- 长度语义正确：记录长度按原始字节计算，`\r\n`（CRLF）与 `\n`（LF）不计入；`\r` 紧跟 `\n` 前才作为终止符（`pendingCR` 延迟判定），中间 `\r` 仍计入内容。
- 边界正确：长度恰为 N 通过；N+1 报记录错误（含物理行号）。
- 空白行：先做长度检查，超长空白行（纯空白且 > N 字节）报记录错误，普通空白行仍跳过并计入物理行号。
- 内存有界：`readRecordLine` 仅累计最多 N 个内容字节，超长部分在 `bufio.Reader` 底层分块读取过程中被丢弃，不整条累计。
- 退出码：无错误 0；非法 N（0/67108865/非整数）与旧模式显式 JSONL 专属标志 1；超长行（stop/skip）2；流读写错误 3。
- 保留能力：旧模式（无 `--jsonl`）行为不变，`--jsonl` 既有 stop/skip、LF/CRLF/末行无换行、空白行跳过、逐条流式输出等能力保持。

## 验证结果

- `gofmt -l`：无输出（格式正确）。
- `go test ./...`：`ok github.com/jmespath/jp`（53 个测试全部通过，0 失败）。
- `go test -coverprofile=coverage.out ./...`：`coverage: 39.4% of statements`。
  - `processJSONL` 95.2%，`readRecordLine` 82.1%。
  - `main/runMainAndExit/errMsg/runMain/runJSONL` 显示 0.0% 是因为这些函数由 CLI 级子进程（exec）测试覆盖，不计入同一测试进程的覆盖率 profile。
- 手工命令核验：
  - `--help` 显示 `--max-record-bytes`（default: 1048576）。
  - `--max-record-bytes=abc` → `Incorrect Usage.` 且退出 1。
  - `--max-record-bytes=0` / `=67108865` → 用法错误退出 1。
  - 旧模式 `--max-record-bytes=10` / `--on-error=skip` → 用法错误退出 1。
  - N=10 边界：10 字节记录（LF/CRLF）通过；11 字节记录退出 2 并报物理行号。
  - skip 遇 3MB 超长行后有界丢弃，继续输出后续 `"ok"` 且最终退出 2。

## 覆盖率实测值

39.4%（无额外阈值要求；不设阈值，仅报告实测值）。

## 快照

- source: `ed55c9aabab9da47651594820b05164a412a6379a15f35ddc78558cf738cf35c`
- test:   `abf738d1f144904ead5bd77220191d704782bd604e3c3699831fd5f93a954a83`
- review: `96d6d37ccb5042e3c5115941108e94409da16594238ff4673a107099bea10af8`
- 生成时间：2026-11-27T20:17:41Z

## 后续节点失效

代码变化使旧 `ci_test` 证据失效：`invalidated_nodes = ["ci_test"]`。本轮用户明确不执行 CI 编译/部署/功能测试与 AB/CD。
