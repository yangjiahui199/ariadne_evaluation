# 09 - 真实子进程回归测试落地（第五轮更新）

## 目标

在既有 `--jsonl`、`--on-error=stop|skip`、`--max-record-bytes=N` 实现与测试之上，新增真实子进程（`os/exec` 编译并启动 `jp` 二进制）级自动回归测试：

1. 流式首条输出：写入第一条完整记录后保持 stdin 开启，验证 EOF 之前即可读到首条输出。
2. skip 超长行恢复：`--jsonl --on-error=skip --max-record-bytes=4` 下输入 `[正常, 超长, 正常]`，验证超长行有界丢弃、继续输出下一条、stderr 报物理行号、最终退出 2。

## 变更

- `jp_test.go`（修改）：
  - 新增 `buildJPBinary(t)`：在 `t.TempDir()` 中执行 `go build -o <tmp>/jp .` 生成测试二进制。
  - 新增 `runJPSubprocess`：用 `exec.CommandContext` 带 30s 超时运行，捕获 stdout/stderr 并返回退出码。
  - 新增 `TestJSONLSubprocessStreamsFirstRecordBeforeEOF`：`StdinPipe`/`StdoutPipe`/`StderrPipe` 启动子进程，写入 `{"foo":1}\n` 后保持 stdin 打开，用 `bufio.Reader.ReadString('\n')` + `select`/`time.After` 断言首条输出 `"1"` 在 EOF 前可读；随后写入第二条记录并关闭 stdin，断言第二条输出 `"2"` 且进程退出 0。失败路径通过 `t.Cleanup` 关闭 stdin、杀死并 `Wait` 回收子进程。
  - 新增 `TestJSONLSubprocessSkipOverlongRecovery`：输入 `1\n` + 100000 字节超长行 + `\n2\n`，断言 stdout 为 `1\n2\n`、stderr 含 `line 2` 与 `max-record-bytes`、退出码 2。
- `jp.go`：本轮**无需修改**。现有 `processJSONL` 对每条记录单次 `w.Write` 直接写 `os.Stdout`（无缓冲），`jsonlLineReader`/`discardToEndOfLine` 已实现有界丢弃与物理行号上报；两条真实子进程用例实测通过，未发现流式或 skip 超长行恢复缺陷。

## 验证

- `gofmt -l jp.go jp_test.go`：无输出。
- `go build ./...`：退出 0。
- `go vet ./...`：退出 0。
- `go test -run 'TestJSONLSubprocess' -v ./...`：两条用例均 PASS（约 0.45s/0.53s，含 `go build`）。
- `go test -count=1 ./...`：退出 0（完整 Go UT，含新旧用例）。
- `test/vendor/bats/libexec/bats test/cases`：全部通过（含旧 search.bats 与 jsonl.bats；第 39 条为既有 skip）。
- 未发现需要修复的实现缺陷，因此未改动 `jp.go`；既有断言全部保留，未删除或放宽。
