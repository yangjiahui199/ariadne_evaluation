本轮已完成，新增真实子进程回归测试，未发现需要修复的缺陷（当前实现即通过全部新断言）。

## 新增测试（`jp_subprocess_test.go`）

- **`TestMain`**：用 `go build -o <临时目录>/jp .` 构建真实 JP 二进制（目录 `os.MkdirTemp` 创建、`m.Run()` 后 `os.RemoveAll` 清理），`jpBinary` 包级变量供测试复用。
- **`TestJSONLSubprocessStreamsFirstRecord`**：
  - 启动 `jp --jsonl foo` 子进程，通过 `StdinPipe`/`StdoutPipe` 管理。
  - 写入第一条完整记录 `{"foo":1}\n` 后**保持 stdin 开启**。
  - 对 stdout 的 `*os.File` 设 5s 读截止时间，立刻 `ReadString('\n')`，断言读到 `1\n`（若实现退化为等 EOF 再输出，会触发读超时使测试失败）。
  - 随后关闭 stdin，断言干净退出 0、stderr 为空。
- **`TestJSONLSubprocessSkipOverlongRecovery`**：
  - 启动 `jp --jsonl --on-error=skip --max-record-bytes=5 @`。
  - 写入 `1\n123456\n2\n`（超长行为 6 字节 > 5）。
  - 断言退出码 2、stdout 为 `1\n2\n`（超长行丢弃后继续处理下一条）、stderr 含 `line 2` 与 `exceeds maximum byte length`。
- 子进程管理与超时：两个测试都用 `context.WithTimeout(30s)` + `exec.CommandContext`，并用 `t.Cleanup` 在失败/提前返回时关闭 stdin、`Kill`+`Wait` 及时回收子进程，避免泄漏与挂起。

## 本地 review 与验证

- `gofmt -l`、`go vet ./...` 干净。
- `go test ./...`：**ok，35 个 Go 测试全部通过**（原 33 + 新增 2，含失败断言全部保留）。
- `go test -coverprofile=coverage.out ./...`：**ok，实测覆盖率 47.5%（statements）**。
- `make test`（bats 28 例 + JMESPath compliance）：全通过。
- 确认临时目录已清理（无残留 `jp-ut-*` 目录）；`coverage.out` 为生成产物（未跟踪）。

## 说明

- 本轮仅新增测试，未改动 `jp.go`（`git status` 中 `jp.go` 的修改来自前两轮）。
- 按约定未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD；未使用参考别名表。