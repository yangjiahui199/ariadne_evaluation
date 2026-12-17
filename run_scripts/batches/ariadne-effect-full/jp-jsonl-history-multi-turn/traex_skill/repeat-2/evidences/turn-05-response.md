已完成子进程级自动回归测试的补充与验证。

## 实现内容（新增 `jp_integration_test.go`）

- `TestMain`：在临时目录 `os.MkdirTemp` 中用 `go build -o <tmp>/jp .` 构建真实 JP 二进制，测试结束后 `os.RemoveAll` 清理临时目录。
- `TestJSONLStreamsFirstRecordWhileStdinOpen`：
  - 通过 `exec.Command` 启动 `jp --jsonl a`，用 `StdinPipe`/`StdoutPipe` 管理进程。
  - 写入第一条完整记录 `{"a":1}\n` 后**保持 stdin 开启**，用带 5s 超时的 `readLineWithTimeout` 立即读取到首条输出 `1`（证明未等 EOF 即输出）。
  - 再写第二条并关闭 stdin，读到 `2\n`，`cmd.Wait()` 退出 0。
  - 失败路径用 `defer` 关闭 stdin、`Kill` 进程、排空 stdout，及时清理。
- `TestJSONLSkipOverlongLineRecovery`：
  - `CommandContext`（15s 超时）启动 `jp --jsonl --on-error=skip --max-record-bytes=5 @`。
  - 输入物理行：1 `123`、2 空白、3 超长（1000 字节）、4 `789`。
  - 校验：退出码 2；stdout 为 `123\n789\n`（skip 丢弃超长行后继续处理下一条）；stderr 含 `line 3`（空白行计入物理行号）。

## 验证结果

- `gofmt`、`go vet ./...` 均通过。
- 两个集成测试 `-v` 单独运行均 PASS。
- `go test -race -count=1 ./...` → `ok github.com/jmespath/jp`（全部通过，无数据竞争）。
- `go test -count=1 ./...` → `ok github.com/jmespath/jp`。
- `go test -count=1 -coverprofile=coverage.out ./...` → **实测覆盖率 60.6% of statements**（未设阈值；子进程测试不增加被测二进制覆盖率，属于端到端行为验证）。

按函数细分：`readRecord` 95.5%、`processJSONL` 91.3%、`runJSONL` 85.0%、`errMsg` 100.0%、`runMain` 3.8%；`main`/`runMainAndExit` 0.0%（涉及 `os.Exit`）。

## 缺陷排查

本轮仅新增测试文件，未修改 `jp.go`；两个新集成测试对真实子进程的流式输出、skip 超长恢复、物理行号与退出码均按预期通过，未发现本轮需求相关的缺陷。原有 Go 单测、BATS 用例与旧模式均未改动、保持通过。

未执行 CI 编译/部署/功能测试与 AB/CD。子进程与临时目录在测试中已及时清理，`coverage.out` 按指令生成于仓库根目录。