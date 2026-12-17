本轮核验与回归修复完成。以下是结果报告。

## 一、累计需求与实现核验（对照 5 轮需求）

| 需求 | 实现位置 | 状态 |
|---|---|---|
| `--jsonl` 逐行读 stdin/`-f`，按序输出紧凑 JSON（含 null），空白行跳过但计物理行号，LF/CRLF/末行无换行，空输入退出 0，表达式只编译一次，流式即时输出 | `runJSONL`/`processJSONL`/`readLineLimited` | ✅ |
| `--on-error=stop\|skip`（默认 stop）：坏 JSON/同行多值/尾随垃圾/求值错误报物理行号；stop 保留已输出并退出 2；skip 跳过继续最终退出 2；流读写错误退出 3；非法值退出 1 | `processJSONL`/`validOnError` | ✅ |
| `--max-record-bytes=N`（默认 1048576，范围 1..67108864）：长度不含 LF/CRLF，N 允许 N+1 报错，空白行先查长度，超长有界丢弃，非法 N 与旧模式显式传入退出 1 | `readLineLimited`/`validMaxRecordBytes` | ✅ |
| 子进程级回归（流式首条输出、skip 超长恢复） | `subprocess_test.go` | ✅ |
| 表达式入口：位置/`-e` 分别可用；`--jsonl` 下两者同给、语法错误、`--ast`+`--jsonl`、开启的 `--unquoted`+`--jsonl` 均退出 1；`--unquoted=false` 不算开启 | `runMain` | ✅（见下述修复） |

## 二、发现并修复的回归

上一轮把「位置表达式 + `-e` 同时提供」做成了**全局校验**，导致旧模式 `jp -e expr positional` 从「`-e` 优先、忽略位置参数」变成报错退出 1，违反「旧 CLI 行为保持不变」。

**修复**：将该校验收敛到 `--jsonl` 模式（`jp.go:85` 增加 `c.Bool("jsonl") &&` 条件）。现在：
- `--jsonl -e expr positional` → 用法错误退出 1（需求保留）；
- 旧模式 `-e expr positional` → `-e` 优先、位置参数忽略、退出 0（旧行为保留）。

并新增回归测试锁定该行为：Go 子进程 `TestJPOldModeExprFileTakesPrecedence`、bats「Old mode -e takes precedence over positional」。

## 三、完整业务改动范围

- **生产代码**：`jp.go`（新增 `--jsonl`/`--on-error`/`--max-record-bytes` flag；`runJSONL`/`processJSONL`/`parseJSONLine`/`readLineLimited`/`validOnError`/`validMaxRecordBytes`；`main()` 处理 flag 解析错误退出 1；`runMain` 表达式入口与 `--jsonl` 组合校验）。
- **测试**：`main_test.go`（单元）、`subprocess_test.go`（真实子进程 + `TestMain` 构建临时二进制）、`test/cases/search.bats`（CLI 回归）。
- **文档**：`README.md`（JSON Lines Mode 章节：输入方式、流式、空白行、字节限制、stop/skip、退出码）。

## 四、本轮真实输出与退出码（已保存）

| 命令 | 真实退出码 | 关键输出 |
|---|---|---|
| `go vet ./...` | **0** | （无输出） |
| `go test -race -count=1 ./...` | **0** | `ok github.com/jmespath/jp 1.639s` |
| `go test -count=1 ./...` | **0** | `ok github.com/jmespath/jp 0.501s` |
| `go test -count=1 -coverprofile=coverage.out ./...` | **0** | `ok ... coverage: 45.1% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | **0** | `1..32`，31 通过、1 跳过（含新增 2 条） |
| `test/jp-compliance -d test/compliance/ -e ./jp` | **0** | `OK` |

## 五、实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 45.1%**。明细：

- `processJSONL`：87.0%
- `readLineLimited`：87.5%
- `parseJSONLine`：100%
- `validOnError`：100%
- `validMaxRecordBytes`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%（CLI 装配层，由子进程测试与 bats 覆盖，不计入单元覆盖率）

工作区改动：`jp.go`、`README.md`、`test/cases/search.bats` 已修改；`main_test.go`、`subprocess_test.go`、`coverage.out` 为累计新增/产物，均未提交。无遗留测试子进程或临时文件。