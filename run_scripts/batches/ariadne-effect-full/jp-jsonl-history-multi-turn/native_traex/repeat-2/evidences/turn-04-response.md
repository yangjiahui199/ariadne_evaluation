本轮已完成。结果如下。

## 实现（`jp.go`）

- 新增 `--max-record-bytes`（StringFlag，默认 `1048576`）；常量 `defaultMaxRecordBytes = 1<<20`、`maxRecordBytesLimit = 1<<26`（67108864）。
- `parseMaxRecordBytes`：`strconv.Atoi` + 范围校验 `1..67108864`，非法值报用法错误（退出 1）。
- `runMain`：旧模式（未加 `--jsonl`）下若显式传入 `--on-error` 或 `--max-record-bytes`，报用法错误退出 1（用 `c.IsSet` 判断显式设置，忽略默认值）。
- `runJSONL`：解析 `--max-record-bytes` 后传给 `processJSONL`。
- 行读取重构为有界实现，替换原先的 `ReadBytes('\n')`：
  - `readLine`：用 `ReadSlice('\n')` 分块读，仅在 `maxBytes+2` 内累积（+2 容纳 CRLF），超长则进入丢弃模式，不把整条超长记录留在内存。
  - `appendRawLine`：超过 `capBytes` 立即返回 overlong 并丢弃后续 chunk（有界内存）。
  - `finishLine` + `stripLineTerminator`：在完整累积后再剥离末尾 LF 或 CRLF，正确处理 CR 跨缓冲区边界的场景；长度比较基于「不含 LF/CRLF」的内容字节。
- 长度规则：内容字节数 `N` 允许、`N+1` 判 overlong；空白行同样先过长度检查（overlong 优先于「跳过空行」）。overlong 作为记录错误：stop 退出 2 停止，skip 丢弃后继续读下一条并最终退出 2。

## 测试

- `jp_test.go` 扩至 33 个用例，新增：字节边界（LF/CRLF/末行无换行）、CR 跨缓冲区边界、空白行超长、空输入、跨多 chunk 超长、超长后恢复、`--max-record-bytes` 的 stop/skip、`parseMaxRecordBytes` 边界值。
- `test/cases/jsonl.bats` 扩至 17 个 JSONL 用例，新增：非法 N 退出 1、超长 stop/skip 退出 2、旧模式显式传 `--on-error`/`--max-record-bytes` 退出 1。

## 本地 review 与验证

- `gofmt -l`、`go vet ./...` 干净；`go build ./...` 通过。
- 手动验证：超长 stop（rc 2，后续记录未输出）、超长 skip（rc 2，丢弃后继续输出 `2`）、非法 N（rc 1）、旧模式显式传 flag（rc 1）；流式即时输出仍正常。
- `go test ./...`：**ok（33/33 通过）**。
- `go test -coverprofile=coverage.out ./...`：**ok，实测覆盖率 47.5%（statements）**；`readLine`/`appendRawLine`/`finishLine`/`stripLineTerminator`/`parseMaxRecordBytes`/`parseOnError`/`jsonlExitCode` 均 100%，`processJSONL` 88.4%。
- `make test`（bats 28 例 + JMESPath compliance）：全通过。

## 说明

- 按约定本轮未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD。
- 已保留前两轮能力（`--on-error`、空行/CRLF/末行无换行/空输入、流式输出、编译一次等）。
- `coverage.out` 为生成产物（未跟踪）；未使用参考别名表。