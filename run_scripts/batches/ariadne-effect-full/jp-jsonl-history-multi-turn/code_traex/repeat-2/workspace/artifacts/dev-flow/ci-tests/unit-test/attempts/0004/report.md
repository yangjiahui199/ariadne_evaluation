# unit_test 报告（ci_test 阶段，attempt 0004）

- 时间（UTC）：2026-11-27T20:46:39Z
- 结论：passed
- 代码快照：source_snapshot=ed55c9aa...（jp.go）、test_snapshot=493978ee...（jp_test.go），与 implementations/source.json 一致
- 覆盖率口径：语句（statements），无阈值要求

## 命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp 0.677s |
| `go test -coverprofile=coverage.out ./...` | 0 | ok github.com/jmespath/jp 0.603s coverage: 39.4% of statements |
| `go test -v ./...` | 0 | PASS（54 个测试，0 失败） |
| `go vet ./...` | 0 | 无告警 |
| `gofmt -l jp.go jp_test.go` | 0 | 无输出（格式干净） |
| `go tool cover -func=coverage.out` | 0 | total: (statements) 39.4% |

## 实测覆盖率

- 总语句覆盖率：39.4%
- processJSONL：95.2%
- readRecordLine：82.1%
- main/runMainAndExit/errMsg/runMain/runJSONL：0.0%（由 CLI 子进程 exec 集成测试覆盖，不属于同进程 coverage profile 统计范围）

## 覆盖的关键行为

- 真实子进程流式输出：启动真实 jp 子进程，写入首条完整记录后保持 stdin 开启即读到首条输出（TestCLIJSONLStreamsFromStdin，含子进程 kill+reap 与有界超时）。
- skip 模式超长行恢复：2MiB 超长行被有界丢弃后继续处理下一条正常记录、stderr 报物理行号、最终退出 2（TestCLIJSONLSkipOverlongLineThenNextRecordLarge）。
- 字节长度边界：N 允许、N+1 记录错误（LF/CRLF/末行无换行三种行结束）。
- 多字节 UTF-8 按原始字节计数；空白行先检查长度（限制内跳过、超长视为记录错误）。
- 超长行恢复：stop 保留已输出并退出 2；skip 有界丢弃后继续读下一条并最终退出 2。
- 非法 N（越界/非整数）与旧模式显式传入 --on-error/--max-record-bytes 均退出 1。
- 流读/写错误退出 3，on-error stop/skip 策略与物理行号报错，旧模式回归。
- 测试子进程与临时文件治理：测试编译二进制在临时目录准备，TestMain 在套件结束后清理该目录；子进程读/写/等待均有界超时，失败/超时路径回收子进程。

## 结论

`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 均退出 0，54 个测试全部通过，实测语句覆盖率 39.4%，无额外阈值要求，unit_test 通过。
