已完成真实子进程回归测试并完成本地验证，全程本地完成，未执行 CI 编译/部署/功能测试阶段，也未执行 AB/CD。

## 实现内容（`jp_test.go` 新增）

新增两个启动真实 `jp` 子进程的回归测试，配套子进程管理与超时工具：

- `buildJP`：在 `t.TempDir()` 中 `go build` 出 `jp` 二进制（`GOPROXY=off`，`envWith` 正确覆盖既有环境变量键），临时目录随测试结束自动清理。
- `startJP`/`jpProc`：`exec.Command` 启动子进程，用 `StdinPipe`/`StdoutPipe` 建流式管道，`syncBuffer` 以互斥锁捕获 stderr（避免与子进程 stderr 拷贝 goroutine 数据竞争），`t.Cleanup` 在测试提前失败时关闭 stdin、kill 并 reap 子进程。
- `wait`（带超时，超时即 kill）、`readLineWithTimeout`、`readAllWithTimeout`：自行实现超时与管道读取。
- `TestJSONLSubprocessStreamsBeforeEOF`：写入第一条完整记录后保持 stdin 开启，用带超时的行读取验证此时即可读到首条输出（证明非 EOF 前流式输出）；再写第二条、关闭 stdin，校验退出 0。
- `TestJSONLSubprocessSkipOversizedRecovers`：`--on-error=skip --max-record-bytes=3`，写入 `1`、超长的 `1234`、`2`，关闭 stdin；校验 stdout 为 `1\n2\n`（超长行被丢弃、下一条正常记录继续处理）、stderr 含 `line 2`（物理行号）、退出码为 2。

未删除任何既有断言，原测试套件与旧模式保持不变。

## 缺陷结论

本轮新增的两项子进程场景在现有实现上**首次运行即通过**，未发现需要修复的生产代码缺陷（流式即时输出、skip 超长恢复、物理行号、退出码均符合要求），因此本轮仅新增测试，未改动 `jp.go` 与 `search.bats`。

## 验证结果

- `go test ./...` → `ok`，退出 0（含两个新子进程测试）。
- `go test -race ./...` → `ok`，退出 0（验证 stderr 捕获与 goroutine 无数据竞争）。
- `go test -coverprofile=coverage.out ./...` → `coverage: 50.8% of statements`，退出 0。
  - 说明：子进程测试运行的是未插桩的独立 `jp` 二进制，因此 `main`/`runMainAndExit`/`errMsg`/`runMain`/`runJSONL`/`validOnError` 在 Go 覆盖率中仍为 0%（由子进程测试与 bats 在 CLI 层覆盖）；JSONL 核心保持 `runJSONLReader` 97.1%、`isBlankLine`/`evalJSONLLine` 100% 等。
- bats CLI 用例：`37 tests, 36 ok, 1 skipped`，退出 0。
- JMESPath 合规测试（旧模式回归）：`OK`。
- `gofmt -l` 干净、`go vet ./...` 通过。

## 备注

- 覆盖率是实测值，未设阈值；本轮未新增生产代码，故覆盖率与上轮一致（50.8%）。
- `jp_test.go` 为新增未跟踪文件，`coverage.out` 为覆盖命令产物（未跟踪），`./jp` 已被 `.gitignore` 忽略。
- 本轮未使用参考别名表。