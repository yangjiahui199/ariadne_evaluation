完成。

本轮 implement 阶段已按 `dev_flow/implement` 完成 REQ-2（按第一个写入错误停止并返回累计字节）：

- `color.go`：新增未导出 `setWriter`/`unsetWriter`（返回 `(n int, err error)`），公开 `SetWriter`/`UnsetWriter` 委托并忽略错误（签名不变）；`Fprint`/`Fprintf` 去掉 `defer`，改为顺序写前缀→正文→复位，任一步出错立即返回累计 `n` 与该错误并停止后续片段；成功路径 `n` 与输出序列不变，颜色禁用路径只计正文、仅传播正文错误；更新对应 GoDoc。
- `color_test.go`：新增 `failWriter` 与 `TestColorWriteErrorPropagation`，覆盖前缀/正文/复位三种失败点（Fprint 与 Fprintf）及禁用路径。

本地 review 通过（仅改 `color.go`/`color_test.go`，未动 `go.mod`/`go.sum`/`color_windows.go` 等禁止路径，未改任何公开签名）；精确 UT 命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0，`ok github.com/fatih/color`。

产物已更新：`implementation.json`、`source.json`（快照 `source=3866449b…`、`test=8c64ff6b…`、`review=8220918f…`）、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json`、`logs/implement.log`，并已写入固定结果 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。