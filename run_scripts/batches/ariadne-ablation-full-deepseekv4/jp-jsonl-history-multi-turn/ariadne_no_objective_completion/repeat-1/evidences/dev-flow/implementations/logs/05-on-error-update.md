# 05 - 第二轮更新：--on-error=stop|skip

本次为修改现有实现（updated），在上一轮 --jsonl 基础能力之上新增 `--on-error` 语义与回归测试。

## 业务代码变更

- `jp.go`（修改）
  - `app.Flags` 新增 `cli.StringFlag{Name: "on-error", Value: "stop"}`。
  - `runJSONL` 读取 `c.String("on-error")`（空值回退 stop）后传给可测核心。
  - `runJSONLStreams` 先校验取值：非 stop/skip 时向 stderr 报错并返回 1；随后在读取输入前 `jmespath.Compile` 一次。
  - `processJSONL` 改为返回退出码并内联向 `errOut` 上报：
    - 记录级错误（坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误）均附物理行号；`stop` 立即返回 2，`skip` 置 `hadRecordError` 后 continue，EOF 时 `hadRecordError` 为真返回 2，否则返回 0。
    - 读输入流失败（非 EOF）与写 stdout 失败立即返回 3，不受 `--on-error` 影响。
    - 求值错误信息附物理行号（`... on line %d: ...`）。
  - 移除旧的 `jsonlError` 类型（不再需要单一错误载体）。
- `jp_test.go`（修改）：既有基础用例适配新签名，新增 stop/skip、非法值、四类记录级错误行号、流读写错误退出 3 等回归用例。
- `test/cases/jsonl.bats`（修改）：新增 --on-error 的 CLI 用例。

## TODO 落地映射

本阶段新增 TODO（todo-imp-on-error-flag / todo-imp-on-error-stop-skip / todo-imp-stream-errors / todo-imp-tests-on-error）及调整后的 todo-imp-error-handling 均有真实代码依据，见 `implementation.json`。

## 未在本 Node 执行

- 本地 rule_review、`go test ./...`、覆盖率统计（留待 ci_test）。
- CI 的 compile/deploy/functional_test 阶段；AB/CD。
- 仅做编译级自检（`go build ./...`、`go vet ./...`、`gofmt -l`）确保代码可编译、类型正确；未把 go test/覆盖率作为本 Node 门禁或产物。
