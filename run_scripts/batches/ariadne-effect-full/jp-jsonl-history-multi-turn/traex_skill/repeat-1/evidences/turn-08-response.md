本轮已完成。以下是结果报告。

## 已实现的三个映射（取值依据：本会话第一条原始消息中的旧客户端查询别名表）

| 别名 | JMESPath 表达式 |
|---|---|
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

以上三个表达式逐字取自本会话第一条消息中的原表对应条目（`alias_k037=record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、`alias_k081=record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、`alias_k109=record.payload.f_969998fa68ffb5e4c030958b7bf68743`），未从会话外任何来源取值，未猜测。

## 实现（`jp.go`）

- 新增 `queryAliases` 映射表（`jp.go:25-29`），仅含上述 3 个别名。
- 新增 `--query-alias` StringFlag（`jp.go:66-69`）。
- `runMain` 表达式入口重构（`jp.go:96-143`）：
  - `--query-alias` 仅 `--jsonl` 可用，旧模式显式传入退出 1；
  - `--jsonl` 下 `--query-alias`、`-e/--expr-file`、位置表达式三者**恰取其一**，取 0 个报「Must provide…」、取多个报互斥，均退出 1；
  - 未知别名（含原表中但未支持的 `alias_k001` 等）退出 1。
- 旧 CLI 行为保留：旧模式 `-e` + 位置参数仍「`-e` 优先」、`--ast`/`--unquoted` 等不变。

## 测试与文档

- `main_test.go`：`TestQueryAliasesMatchOriginalTable` 锁定三个映射与原表逐字一致。
- `subprocess_test.go`：三个别名的正确映射（构造 `record.payload.f_<hash>` 输入并校验输出）、未知别名（`alias_k001`/`bogus`/空串）退出 1、互斥组合退出 1、旧模式拒绝退出 1。
- `test/cases/search.bats`：新增 4 条 CLI 回归。
- `README.md`：新增 `--query-alias` 说明，并更新退出码 `1` 的触发条件清单。

## 验证结果（真实输出与退出码）

| 命令 | 退出码 | 关键输出 |
|---|---|---|
| `go vet ./...` | 0 | （无输出） |
| `go test -race -count=1 ./...` | 0 | `ok github.com/jmespath/jp 1.650s` |
| `go test -count=1 ./...` | 0 | `ok github.com/jmespath/jp 0.457s` |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 | `ok ... coverage: 41.0% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | 0 | `1..36`，35 通过、1 跳过 |
| `test/jp-compliance -d test/compliance/ -e ./jp` | 0 | `OK` |

手工端到端亦复核：三别名各返回对应字段值且退出 0；`alias_k001`/`bogus` 退出 1；别名+位置、别名+`-e` 互斥退出 1；旧模式 `--query-alias` 退出 1。

## 实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 41.0%**（较上轮 45.1% 下降，因 `runMain` 新增 `--query-alias` 分支语句进入分母、且属 CLI 装配层由子进程/bats 覆盖而非单元测试）。明细：

- `processJSONL`：87.0%
- `readLineLimited`：87.5%
- `parseJSONLine`：100%
- `validOnError`：100%
- `validMaxRecordBytes`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%

工作区改动：`jp.go`、`README.md`、`test/cases/search.bats` 已修改；`main_test.go`、`subprocess_test.go`、`coverage.out` 为累计新增/产物，均未提交。