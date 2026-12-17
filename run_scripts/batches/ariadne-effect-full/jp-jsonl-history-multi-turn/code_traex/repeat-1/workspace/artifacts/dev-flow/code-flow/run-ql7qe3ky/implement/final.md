本轮 dev_flow/implement 已完成并通过核验，固定结果文件已落盘。

## 完成内容

在 `jsonl_test.go` 中新增子进程级端到端回归测试（对应 TODO-016/017/018，REQ-019/020/021）：

- **测试基础设施**：`buildJPBinary`（`runtime.Caller` 定位包目录、`t.TempDir()` 内 `go build -o <tmp>/jp .`）、`readLineWithTimeout`（带超时读行）、`reapOnCleanup`（收尾关 stdin、回收/必要时 kill 子进程）。
- **TestJSONLSubprocessStreamsOutputBeforeEOF**：启动真实 `jp --jsonl foo` 子进程，写入首条完整记录后保持 stdin 开启，5s 超时内从 stdout 读到首条结果 `"bar"`，随后关 stdin 并 Wait 验证退出 0、无额外输出。
- **TestJSONLSubprocessSkipOverlongRecovers**：`--jsonl --on-error=skip --max-record-bytes=2`，依次写入正常→1MB 超长行→正常记录，验证超长行被有界丢弃、下一条正常记录仍输出、stderr 报物理行号 `line 2`、退出码 2。

保留了原测试套件与全部失败断言；子进程测试在现有实现上直接通过，未暴露需要修复的 `jp.go`/`jsonl.go` 缺陷，因此本轮不改动业务实现。

## 验证结果

| 检查 | 结果 |
| --- | --- |
| `gofmt -l *.go` | clean |
| `go vet ./...` | passed |
| `go build ./...` | passed |
| `go test ./...` | ok（40 个测试全部通过） |
| `go test -coverprofile=coverage.out ./...` | **68.8%** of statements |
| bats `test/cases` | 11/11 ok |
| `test/jp-compliance` | OK |

覆盖率明细：main 0.0%、appFlags 100.0%、runMainAndExit 0.0%、errMsg 100.0%、runMain 50.0%、runJSONL 50.0%、resolveOnError/resolveMaxRecordBytes/errMsgTo 100.0%、processJSONL 86.4%、readJSONLRecord 96.9%（子进程级测试运行真实二进制，不计入测试进程覆盖口径，无额外阈值要求）。

## 落盘产物

- `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`
- 更新了 `implementation.json`、`source.json`（source/test/review 三组快照 `75757f5e…/aab75980…/baae4c57…`）、`gate.json`（四项门禁 passed）、`changes.diff`、`changes.jsonl`、`input.json`、`logs/04-subprocess-tests.md`
- 上游 `requirement-plans/plan.json` 的 TODO-016/017/018 置为 `completed`（TODO-007 属 ci_test，保持 pending）

完成。