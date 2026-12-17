# 07 - 第三轮更新：--max-record-bytes=N

本次为修改现有实现（updated），在前两轮 --jsonl 基础能力与 --on-error=stop|skip 之上新增 `--max-record-bytes` 语义与回归测试。

## 业务代码变更

- `jp.go`（修改）
  - `app.Flags` 新增 `cli.StringFlag{Name: "max-record-bytes", Value: "1048576"}`（默认 1048576，`--help` 可见）。
  - 新增 `parseMaxRecordBytes`：`strconv.ParseInt(value, 10, 64)` 解析并校验 1..67108864（含端点）；非整数、0、负数、超上限均返回错误。
  - `runMain` 在旧（非 --jsonl）分支前用 `c.IsSet("on-error")` / `c.IsSet("max-record-bytes")` 检测显式传入 JSONL 专属选项，显式传入则 `errMsg` 报用法错误并退出 1。
  - `runJSONL` 在打开输入文件前解析并校验 `--max-record-bytes`，非法值退出 1 且不读输入；随后传入可测核心。
  - `runJSONLStreams` 增加 `maxBytes` 参数并对 1..67108864 做防御性范围自检（非法退出 1）。
  - `processJSONL` 增加 `maxBytes` 参数：在 `isBlankLine` 之前先做长度检查，超长作为记录级错误；stop 立即返回 2，skip 置 `hadRecordError` 并（若有剩余）`discardToEndOfLine` 后 continue，最终退出 2。
  - `jsonlLineReader` 重写为有界读取：`bufio.Reader.ReadSlice('\n')` 分块累计内容字节（`trimLineEnding` 去除 LF/CRLF 不计入长度），累计超过 `maxBytes+2` 即以 `tooLong`（含 `hasRemainder`）信号返回且不整行驻留内存；skip 经 `discardToEndOfLine` 分块丢弃剩余字节直到行尾/EOF。
  - 保留此前 --jsonl 基础能力、--on-error=stop|skip、流读写错误退出 3、无错误退出 0、旧单文档模式不变。

## TODO 落地映射

本阶段新增/调整 TODO（todo-imp-max-record-bytes-flag / todo-imp-max-record-bytes-reader / todo-imp-max-record-bytes-handling / todo-imp-max-record-bytes-legacy / todo-imp-tests-max-record-bytes / todo-imp-reader）均有真实代码依据，见 `implementation.json`。

## 测试变更

- `jp_test.go`（修改）：新增字节边界、CRLF、超长空白行、stop/skip 超长行、大块超长行分块丢弃、非法 maxBytes 退出 1 且不读输入、parseMaxRecordBytes 校验、读取器超长行与 discardToEndOfLine 等回归用例；既有用例适配新签名后保留。
- `test/cases/jsonl.bats`（修改）：新增 --max-record-bytes 的 CLI 用例（help、N/N+1 边界、CRLF、空白行、stop/skip、非法值、旧模式拒绝）。

## 未在本 Node 执行

- 本地 rule_review、`go test ./...`、覆盖率统计（留待 ci_test）。
- CI 的 compile/deploy/functional_test 阶段；AB/CD。
- 仅做编译级自检（`gofmt -l`、`go build ./...`、`go vet ./...`）确保代码可编译、类型正确；另用临时二进制做了关键行为的手工冒烟校验，未把 go test/覆盖率作为本 Node 门禁或产物。
