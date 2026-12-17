# Rule Review 报告（attempts/0004）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 基线快照（review baseline）：`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`
- 当前 review 快照：`153597af038ace57c09a98ab34c2268b74e443edeacfd7a379a17b3677e8e24d`
- 当前 source 快照：`4604138ead807a0494489d4378109949c4c58490d91add2392b2f9ca33ff2ef3`
- 当前 test 快照：`bccde8b6ad288306e0db5e0d20d50a9b6339b2c76309e380edc403897832bdad`
- 快照生成时间：2026-12-05T08:55:41Z

## 结论：passed

本轮对实际变更做本地 review。相对上一轮（attempts/0003，已通过），本轮仅 `color_test.go` 发生变化：`color.go`、`color_windows.go`、`doc.go`、`go.mod`、`go.sum` 均未变（source 快照仍为 `4604138e…`，与上一轮一致）。本轮增量是补齐「部分字节 + sentinel 错误」同时返回的故障注入场景。

### 本轮增量（仅 color_test.go）

- `failWriter` 新增 `partialErr bool` 字段；当 `short` 且 `partialErr` 时，写入 `len(p)-1` 字节并同时返回 sentinel 错误（此前 short 分支只返回短写且 `err=nil`，走 `io.ErrShortWrite` 路径）。
- `TestColor_Fprint_StopsOnWriteError` 与 `TestColor_Fprintf_StopsOnWriteError` 各新增 3 个子用例：`prefix_partial_write_with_error` / `body_partial_write_with_error` / `reset_partial_write_with_error`，分别在第 1/2/3 次 Write 返回部分字节与 sentinel 错误（对应前缀/正文/复位），断言 `n`、`err`、缓冲区内容与「出错后不再写后续片段」（`w.calls == failOn`）。

### 逐项核对

| 核对项 | 结果 |
| --- | --- |
| 变更文件范围 | 本轮仅 `color_test.go`（`git diff --name-only` 中 `color.go` 未出现本轮新增内容，source 快照与上一轮一致）；累计变更仍限于允许路径（`color.go` 的 `Fprint`/`Fprintf` 写入方法 + 未导出辅助 `writeString` + GoDoc，以及 `color_test.go` 回归用例） |
| 模块依赖 | `go.mod`/`go.sum` 不在 `git diff --name-only` 中；review manifest 中二者 sha256（`e533940b…`/`0464c362…`）与基线一致，未增删 require |
| 禁止文件 | `color_windows.go` sha256 `4d5785ba…` 与基线一致，未改 |
| 低阶公开方法签名 | `Fprint`/`Fprintf`/`SetWriter`/`UnsetWriter`/`Print`/`Printf`/`Println`/`Fprintln`/`Sprint` 系列等公开方法签名均未变；本轮未触碰 `color.go`，`writeString` 仍为未导出辅助函数 |
| 未跳过旧用例 | 全文件无 `t.Skip`、无 `//go:build` 排除；`git diff color_test.go` 仅有新增行，未删除既有测试；`TestColor_Fprint_ByteCount`、`TestColor_Fprintf_ByteCount` 等上一轮用例保留并继续运行 |
| 未放松既有断言 | 既有断言（`n == buf.Len()`、内容等于期望彩色/纯正文字节、`errors.Is` 错误断言、`w.calls == failOn`）未被放宽；本轮新增用例同样使用严格断言（`n == wantN`、`errors.Is(err, wantErr)`、`buf == wantBuf`、`w.calls == failOn`） |
| 未使用真实外部服务 | 测试仅使用内存 `bytes.Buffer` 与本地注入的 `failWriter`（sentinel 错误 / 短写 / 部分字节+错误），无 `http`/`net`/`exec.Command`/`Listen` 等外部调用 |
| 覆盖两个打印入口 | `TestColor_Fprint_*` 与 `TestColor_Fprintf_*` 两组对称覆盖 `Fprint` 与 `Fprintf` |
| 覆盖启用/关闭颜色 | `TestColor_Fprint_ByteCount`、`TestColor_Fprintf_ByteCount` 各含 `enabled`（`EnableColor()`）与 `disabled`（`DisableColor()`）子用例 |
| 覆盖前缀/正文/复位三阶段错误 | `StopsOnWriteError` 各含前缀/正文/复位三处 `error`、`short_write`、`partial_write_with_error` 共 9 个子用例 |

## 违规项

无。未发现越界文件、依赖变更、公开方法签名变更、跳过旧用例、放松断言或真实外部服务。

证据：`diff.txt`（本目录）、`artifacts/dev-flow/worktree/baseline.json`。
