已完成 `--jsonl` 模式的实现与验证。以下是本轮结果报告。

## 实现（`jp.go`）

- 新增 `--jsonl` 布尔 flag（`jp.go:30-33`），`runMain` 在 `--ast` 之后分派到新路径（`jp.go:96-98`），旧单 JSON 模式原样保留。
- `runJSONL`（`jp.go:147-174`）：用 `jmespath.Compile` **只编译一次**表达式，再从 stdin 或 `-f/--filename` 读取；语法错误仍按原有 `SyntaxError` 格式报错。
- `processJSONL`（`jp.go:183-224`）+ `readLine`（`jp.go:229-238`）：
  - 逐行读取并**按输入顺序**逐行输出紧凑 JSON（`json.Marshal`），包括 `null` 结果；
  - 空白行（含纯空白）跳过，但**计入物理行号**，坏 JSON 报错时会带上物理行号；
  - 支持 LF、CRLF（剥尾部 `\r`）、末行无换行；
  - 空输入不输出、退出 0；
  - 每解析一条立即写出，stdin 仍开启时也即时输出完整记录（逐条写、不缓冲）；
  - 坏 JSON 立即报错并以非零状态（exit 1）停止，后续行不再处理。

未使用参考别名表；本轮只实现 JSONL 基础能力。

## 回归测试

- `main_test.go`（新增，Go 单测）：覆盖基础输出、顺序保持、null 输出、空白行跳过、坏 JSON 物理行号、CRLF、末行无换行、空输入、坏 JSON 即停、大行（100KB）无截断、以及用 `io.Pipe` 验证「EOF 前即输出」的流式行为。
- `test/cases/search.bats`（新增 4 条 CLI 回归）：stdin、`-f` 文件、空白行+null、坏 JSON 非零退出。

## 验证结果

| 命令 | 结果 |
|---|---|
| `go vet ./...` | 通过（无输出） |
| `go test ./...` | `ok github.com/jmespath/jp` |
| `go test -coverprofile=coverage.out ./...` | `ok ... coverage: 25.4% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | 15 条：14 通过、1 跳过（原有「大数科学计数法」跳过项），新增 4 条全部通过 |
| `test/jp-compliance -d test/compliance/ -e ./jp` | `OK`（旧模式全量合规套件通过） |

## 实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 25.4%**。明细（`go tool cover -func`）：

- `processJSONL`：79.3%
- `readLine`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%（这些是 CLI 装配层，依赖 `cli.Context` 与真实 stdin/stdout，由 bats 集成测试覆盖）

工作区当前改动：`jp.go`、`test/cases/search.bats` 已修改，新增 `main_test.go`、`coverage.out`（覆盖率产物，未提交）。