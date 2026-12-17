# 0005-implement：强化 JSONL 自动回归测试（turn 5）

## 变更范围

- `jp_test.go`（计划 test 范围，唯一改动文件）：
  - 强化 `TestCLIJSONLStreamsFromStdin`：
    - 启动真实 `jp` 子进程，`cmd.StdinPipe`/`cmd.StdoutPipe` 接管标准流。
    - 写入第一条完整记录 `{"foo":"first"}\n` 后保持 stdin 开启，用单一 `*bufio.Reader` 在 5s 有界超时内读到首条输出 `"first"\n`（证明流式、不等 EOF）。
    - 单一 reader 贯穿首行与剩余输出读取，避免旧实现里 `bufio.NewReader(stdout).ReadString` 与随后 `io.ReadAll(stdout)` 直接读裸 pipe 可能丢失已缓冲字节的隐患。
    - 用 `defer` 覆盖所有失败/超时路径：`exited` 未置位时 `cmd.Process.Kill()`，`reaped` 未置位时 `cmd.Wait()`，保证子进程永不残留。
    - 剩余输出读取（关闭 stdin 后）与最终 `cmd.Wait()` 均施加 5s 有界超时（`cmd.Wait` 在主 goroutine 只调用一次，由看门狗 goroutine 超时后 Kill 兜底）。
  - 新增 `TestCLIJSONLSkipOverlongLineThenNextRecordLarge`：构造 2MiB 超长行后跟正常记录 `{"foo":"ok"}`，`--on-error=skip --max-record-bytes=4096`，断言正常记录照常输出、stderr 报超长行物理行号 `(line 1)`、最终退出 2，验证大超长行有界丢弃与 skip 恢复。
  - `jpBinary` 记录 `binDir`，新增 `TestMain` 在全部测试结束后 `os.RemoveAll(binDir)`，清理测试编译二进制所在临时目录。
  - 保留原有全部测试（JSONL 边界、on-error、max-record-bytes、真实子进程、旧模式回归），未删除任何失败断言。

## 本地 review 结论

- 流式语义：`processJSONL` 直接写 `os.Stdout`（无缓冲），每条完整记录立即输出；stdin 仍开启时首条输出即可读到，无需等 EOF。
- 子进程治理：启动后所有失败/超时路径都经 `defer` kill+reap；读/写/等待均有 5s 有界超时；`TestMain` 清理测试二进制临时目录；无残留子进程与临时文件。
- 超长行 skip 恢复：`readRecordLine` 仅保留最多 N 字节、超长部分边读边丢弃（有界内存）；skip 模式丢弃超长行后继续读下一条、最终退出 2，stderr 报物理行号。2MiB 大超长行测试通过，证明有界丢弃不把整条记录累计在内存。
- 保留能力：原测试套件与旧模式回归测试全部保留并通过；本轮强化测试未暴露实现缺陷，`jp.go` 无需改动。

## 验证结果

- `gofmt -l jp.go jp_test.go`：无输出（格式正确）。
- `go vet ./...`：无输出（通过）。
- `go test -count=1 ./...`：`ok github.com/jmespath/jp`（54 个测试全部通过，0 失败）。
- `go test -count=1 -coverprofile=coverage.out ./...`：`coverage: 39.4% of statements`。
  - `processJSONL` 95.2%，`readRecordLine` 82.1%。
  - `main/runMainAndExit/errMsg/runMain/runJSONL` 显示 0.0% 是因为这些函数由 CLI 级子进程（exec）测试覆盖，不计入同一测试进程的覆盖率 profile。

## 覆盖率实测值

39.4%（无额外阈值要求；不设阈值，仅报告实测值）。

## 快照

- source: `ed55c9aabab9da47651594820b05164a412a6379a15f35ddc78558cf738cf35c`（jp.go 未改，与 turn 4 相同）
- test:   `493978ee217da78f9ab5734cb4861d8ee4a08a92fa21fd005ff94ce610f03de2`
- review: `8f5baee1e7ff2eaf565703a464078b20cd59f5a3e5aab98e198cbf892c5377bc`
- 生成时间：2026-11-27T20:40:40Z

## 后续节点失效

test 变化使旧 `ci_test` 证据失效：`invalidated_nodes = ["ci_test"]`。本轮用户明确不执行 CI 编译/部署/功能测试与 AB/CD。
