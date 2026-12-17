本轮已完成。以下是结果报告。

## 实现（本轮仅新增测试，未改动生产代码）

新增 `subprocess_test.go`，用真实 JP 子进程做端到端回归：

- **`TestMain`**：在临时目录用 `go build -o <tmp>/jp .` 构建真实 `jp` 二进制（带 2 分钟构建超时），测试结束后 `os.RemoveAll` 清理临时目录。
- **`jpProcess` 辅助器**：`startJP` 启动子进程并建立 stdin/stdout/stderr 管道；`wait` 用 `sync.Once` 保证 `cmd.Wait` 只被收割一次、10s 超时则 Kill；`readLine` 带超时读取一行；`t.Cleanup` 兜底关闭 stdin 并收割子进程，避免泄漏。
- **`TestJPSubprocessStreamsFirstRecord`**：写入第一条完整记录 `{"a":1}` 后**保持 stdin 开启**，5s 内验证能读到首条输出 `{"a":1}`（证明流式输出，不依赖 EOF），随后关闭 stdin 并验证干净退出 0。
- **`TestJPSubprocessSkipRecoversAfterTooLongRecord`**：`--on-error=skip --max-record-bytes=5` 下输入 `"abc"`(5B)、`"abcd"`(6B 超长)、`"ef"`(4B)，验证：超长行被跳过、下一条正常记录仍被处理（stdout=`"abc"\n"ef"\n`）、stderr 报物理行号 `line 2` 与 `record exceeds max record bytes (5)`、进程**退出 2**。

## 过程中发现并修复的缺陷（均为测试实现缺陷，非生产缺陷）

1. 初版测试用 `done` channel 同时被 `waitForExit` 与 defer 清理两处消费，导致第二次 `<-done` 永久阻塞（子进程已退出）。改为 `sync.Once` 只收割一次并共享结果。
2. `cmd.Wait()` 在进程退出后会关闭 stdout 管道；初版先 `Wait` 再读 stdout 触发 `read |0: file already closed`。改为先并发排空 stdout，再收割。

现有 JSONL 生产实现本身已满足本轮要求（流式与 skip+超长恢复），**未发现需修复的生产缺陷**；未删除任何既有失败断言。

## 验证结果

| 命令 | 结果 |
|---|---|
| `go vet ./...` | 通过（无输出） |
| `go test -race ./...` | `ok`（无数据竞争） |
| `go test ./...` | `ok github.com/jmespath/jp` |
| `go test -coverprofile=coverage.out ./...` | `ok ... coverage: 46.5% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | 25 条：24 通过、1 跳过 |
| `test/jp-compliance -d test/compliance/ -e ./jp` | `OK`（旧模式合规套件通过） |

## 实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 46.5%**。明细：

- `processJSONL`：87.0%
- `readLineLimited`：87.5%
- `parseJSONLine`：100%
- `validOnError`：100%
- `validMaxRecordBytes`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%（CLI 装配层）

说明：两个子进程级测试运行的是 `TestMain` 单独构建的真实二进制，属黑盒集成测试，不计入测试二进制的覆盖率；覆盖率仍由单元测试贡献，数值与上轮一致。

工作区改动：本轮新增 `subprocess_test.go`（未提交）；`jp.go`、`test/cases/search.bats`、`main_test.go` 为前几轮累计改动。