已完成 `--max-record-bytes=N` 的实现、回归测试与本地验证。

## 实现内容（`jp.go`）

- 新增 `--max-record-bytes` 字符串标志，默认 `1048576`（常量 `maxRecordBytesDefault`），上限 `67108864`。
- `runJSONL` 用 `strconv.Atoi` 解析并校验 `1..67108864`，非法（含非整数）→ 用法错误退出 1。
- 旧模式拒绝 JSONL 专用标志：`runMain` 开头在 `!jsonl && (IsSet(on-error) || IsSet(max-record-bytes))` 时报用法错误退出 1。
- 新增 `readRecord`：逐块 `ReadSlice('\n')` 读取，按**原始字节**计长度，**不含 LF/CRLF**；`len == N` 允许、`N+1` 报错；`kept` 只缓冲最多 `maxBytes+1` 字节（用于 CRLF 边界消歧），超长记录其余部分**边读边丢弃、不整体累计内存**。
- `processJSONL`：空白行**先做长度检查**再跳过；`stop` 遇超长行退出 2，`skip` 丢弃后继续读下一条且最终退出 2；流读/写错误始终退出 3。

## 回归测试

- `jp_test.go` 新增：字节边界（N/N+1）、CRLF 计数、空白行超长、超长行 skip 恢复（10000 字节行）、`readRecord` 多块边界与 CRLF 跨块边界（4096 缓冲）、非法 N（`0`/`67108865`/`abc`）、旧模式拒绝 JSONL 标志。
- 既有测试全部更新到新的 `processJSONL(..., maxBytes)` 签名。
- `test/cases/search.bats` 新增 4 项 CLI 用例。

## 验证结果

- `gofmt`、`go vet ./...`、`go build` 均通过；`go test -race -count=1 ./...` 通过。
- `go test -count=1 ./...` → `ok github.com/jmespath/jp`（全部 PASS）。
- `go test -count=1 -coverprofile=coverage.out ./...` → **实测覆盖率 60.6% of statements**（未设阈值）。

按函数细分：`readRecord` 95.5%、`processJSONL` 91.3%、`runJSONL` 85.0%、`errMsg` 100.0%、`runMain` 3.8%；`main`/`runMainAndExit` 仍为 0.0%（涉及 `os.Exit`，未做进程级单测，因此整体覆盖率为 60.6%）。

- BATS CLI 用例：`1..21`，20 通过、1 跳过（既有 skip），新增 4 项全部通过。

未执行 CI 编译/部署/功能测试与 AB/CD；本轮仅用 `go test`（含 `-race`）与本地 bats 验证。`coverage.out` 按指令生成于仓库根目录。