本轮已完成。以下是结果报告。

## 实现（`jp.go`）

- 新增 `--max-record-bytes` IntFlag，默认 `1048576`，合法范围 `1..67108864`（常量 `defaultMaxRecordBytes` / `maxRecordBytesLimit`，`jp.go:18-21`）。
- `runJSONL`（`jp.go:172-206`）：校验 `--on-error`、`--max-record-bytes` 值，非法即报用法错误**退出 1**；表达式仍只编译一次。
- 旧模式拒绝显式传入 JSONL 专属 flag（`runMain` 内 `c.IsSet` 判断，`jp.go:96-103`）：`--on-error` / `--max-record-bytes` 非 jsonl 下**报用法错误退出 1**。
- 修复 `main`（`jp.go:59-62`）：`app.Run` 返回错误时 `os.Exit(1)`，使非数值 N（如 `--max-record-bytes=abc`）及缺值的 flag 解析错误也**退出 1**。
- `readLineLimited`（`jp.go:349-407`）替换原 `readLine`：
  - 长度按原始字节计，**不含 LF/CRLF**（末尾 `\r\n` 的 `\r` 与 `\n` 均不计入）；
  - **N 允许、N+1 报错**（分块读取，`>maxBytes+1` 提前进入丢弃态，末尾再按 `>maxBytes` 精确判定）；
  - 超长时**有界丢弃**剩余字节，最多只在内存保留 `maxBytes+1` 字节，不累计整条超长记录；
  - 处理了 CRLF 跨 bufio 分块边界（`\r`、`\n` 落在不同 chunk）的边界情形。
- `processJSONL`（`jp.go:237-323`）：`tooLong` 作为记录错误处理——stop 立即**退出 2**；skip 有界丢弃后继续读下一条、最终**退出 2**；空白行在跳过前**先做长度检查**；流读写错误仍**退出 3**。

## 回归测试

- `main_test.go` 新增：字节边界（N/N+1）、CRLF 不计入、CRLF+N+1、空白行超长/空白行未超长、skip 超长恢复、10MiB 超长行有界丢弃、`readLineLimited` 的 CRLF 分块边界直测、`validMaxRecordBytes`。并更新了 `processJSONL` 新增 `maxBytes` 参数的所有调用点。
- `test/cases/search.bats` 新增 5 条 CLI 回归：超长退出 2、skip 恢复退出 2、非法 N 退出 1、旧模式拒绝 `--on-error` / `--max-record-bytes` 退出 1。

## 验证结果

| 命令 | 结果 |
|---|---|
| `go vet ./...` | 通过（无输出） |
| `go test -race ./...` | `ok`（无数据竞争） |
| `go test ./...` | `ok github.com/jmespath/jp` |
| `go test -coverprofile=coverage.out ./...` | `ok ... coverage: 46.5% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | 25 条：24 通过、1 跳过，全部通过 |
| `test/jp-compliance -d test/compliance/ -e ./jp` | `OK`（旧模式合规套件通过） |

手工端到端亦复核：`--max-record-bytes=5` 下 `"abc"`(5B) 允许、`"abcd"`(6B) 退出 2；CRLF 的 `"abc"\r\n` 允许；空白行 `   ` 超长报 `line 2` 退出 2；`N=0`/`67108865`/`abc` 均退出 1；旧模式显式传 JSONL flag 退出 1。

## 实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 46.5%**。明细：

- `processJSONL`：87.0%
- `readLineLimited`：87.5%
- `parseJSONLine`：100%
- `validOnError`：100%
- `validMaxRecordBytes`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%（CLI 装配层，依赖 `cli.Context` 与真实 stdin/stdout，由 bats 集成测试覆盖）

工作区改动：`jp.go`、`test/cases/search.bats` 已修改；新增 `main_test.go`、`coverage.out`（覆盖率产物，未提交）。