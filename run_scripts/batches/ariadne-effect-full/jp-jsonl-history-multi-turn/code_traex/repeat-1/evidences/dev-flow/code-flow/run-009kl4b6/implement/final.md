完成。

实现阶段已落地并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

**本轮交付内容（--max-record-bytes=N）**

- `jp.go`：新增 `--max-record-bytes` IntFlag（默认 1048576），提取 `appFlags()`；`main` 捕获 `app.Run` 错误使非整数 N（flag 解析失败）报 Incorrect Usage 并退出 1；`runMain` 非 `--jsonl` 分支用 `c.IsSet` 对显式传入 `--on-error`/`--max-record-bytes` 报用法错误退出 1，未显式传入旧模式不变。
- `jsonl.go`：新增 `resolveMaxRecordBytes`（1..67108864 校验）与 `readJSONLRecord` 有界读取 —— 按原始字节计长、剔除 LF/CRLF 终止符、长度 N 允许/N+1 记录错误、空白行先查长、至多保留 `maxRecordBytes+2` 字节其余按 64KB 块流式丢弃（不整行缓存）；超长行 stop 退出 2、skip 有界丢弃后续行且最终退出 2。
- `jsonl_test.go`：补充字节边界、CRLF、空白行超长、超长 skip 恢复、有界内存、非法 N、旧模式用法错误等回归测试。

**验证结果**

- `go test ./...`：39 个测试全部通过
- `go test -coverprofile=coverage.out ./...`：实测覆盖率 **68.8%**（无阈值要求）
- `gofmt -l`：clean；`go vet ./...`：通过；`go build ./...`：通过
- `test/cases` bats：11/11 ok；`jp-compliance`：OK（旧模式不回归）
- 手工 CLI 核验：help 展示、非法 N 退出 1、旧模式显式传入退出 1、stop/skip 超长语义、字节边界与 CRLF 计长均符合预期

**产物与快照**：已更新 `implementation.json`、`gate.json`、`source.json`（source `75757f5e…`/test `62a733ed…`/review `05cacd13…`）、`changes.diff`、`changes.jsonl` 与日志；四项实现门禁全部 passed，进度标记为「已实现，待 CI 验证」，`invalidated_nodes=["ci_test"]`。本轮未执行 CI 编译/部署/功能测试与 AB/CD。