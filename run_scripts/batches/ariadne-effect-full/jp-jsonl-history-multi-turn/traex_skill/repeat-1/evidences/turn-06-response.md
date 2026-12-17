本轮已完成。以下是结果报告。

## 实现（`jp.go`，仅 `runMain` 入口检查）

- **表达式入口互斥**（`jp.go:85-87`）：位置表达式与 `-e/--expr-file` 同时提供时报用法错误并**退出 1**（`Cannot provide both a positional expression and --expr-file.`）。二者分别单独使用均可正常解析。
- **`--jsonl` 组合校验**（`jp.go:108-115`，置于 jsonl 分派之前、旧 `--ast` 分支之后）：
  - `--ast` + `--jsonl` → 用法错误退出 1；
  - 实际开启的 `--unquoted` + `--jsonl` → 用法错误退出 1。
- **`--unquoted=false` 不算开启**：用 `c.Bool("unquoted")` 判有效值，`--unquoted=false` 时为 false，`--jsonl --unquoted=false` 正常处理（紧凑 JSON、退出 0）。
- 表达式语法错误在两种模式下仍**退出 1**（沿用原有 `errMsg` 语法错误路径，未改动）。
- 旧模式行为保持不变：`-u` 依旧打印不带引号的字符串、`--ast` 依旧打印 AST、单 JSON 模式依旧可用（均经 bats + 合规套件验证）。

## 测试

- `subprocess_test.go`（Go 子进程级）新增 6 条：`-e` 表达式文件可用、同时两种入口退出 1、语法错误退出 1、`--ast`+`--jsonl` 退出 1、`--unquoted`+`--jsonl` 退出 1、`--unquoted=false` 正常且输出仍带引号。
- `test/cases/search.bats` 新增 6 条对应 CLI 回归（同上）。

## README

新增 **JSON Lines Mode** 章节，明确：输入方式（stdin / `-f`）、流式输出（逐条解析即写出、stdin 开启时即时输出）、空白行跳过但计物理行号、字节长度限制（`--max-record-bytes=N`，默认 1048576，范围 1..67108864，不含 LF/CRLF）、stop/skip 策略（`--on-error`），以及退出码 0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误。

## 验证结果

| 命令 | 结果 |
|---|---|
| `go vet ./...` | 通过（无输出） |
| `go test -race ./...` | `ok`（无数据竞争） |
| `go test ./...` | `ok github.com/jmespath/jp` |
| `go test -coverprofile=coverage.out ./...` | `ok ... coverage: 45.1% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | 31 条：30 通过、1 跳过 |
| `test/jp-compliance -d test/compliance/ -e ./jp` | `OK`（旧模式合规套件通过） |

## 实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 45.1%**。明细：

- `processJSONL`：87.0%
- `readLineLimited`：87.5%
- `parseJSONLine`：100%
- `validOnError`：100%
- `validMaxRecordBytes`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%（CLI 装配层）

说明：本轮新增的 `runMain` 入口/组合校验属 CLI 装配层，由 `go test` 中的子进程级测试与 bats 集成测试覆盖，不计入单元测试覆盖率；相较上轮 46.5%，覆盖率因 `runMain` 新增语句进入分母而小幅降至 45.1%，符合预期。

工作区改动：`jp.go`、`test/cases/search.bats`、`README.md` 已修改；`subprocess_test.go` 为本轮新增测试（`main_test.go`、`coverage.out` 为前几轮累计产物，均未提交）。