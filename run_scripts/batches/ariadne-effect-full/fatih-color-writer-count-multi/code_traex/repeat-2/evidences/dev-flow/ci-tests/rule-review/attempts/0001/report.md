# Rule Review — ci_test (round 2 / repeat-2)

## 结论

通过。实际变更仅涉及 `color.go`（写入方法）与 `color_test.go`（相关测试），全部落在任务允许范围内；无禁止文件、无依赖变更、无低阶公开方法签名变更。

## 变更清单（相对基线 git HEAD ae461843）

仅两个业务文件被修改：

- `color.go`
  - `Fprint` / `Fprintf` / `Print` / `Printf`：颜色启用时在返回的 `n` 上累加 `len(c.format()) + len(resetEscape())`（即 ANSI 前缀 + 复位序列字节数）；颜色禁用时 `n` 仅等于正文字节数。实际写入字节不变。
  - 新增未导出辅助函数 `resetEscape()`，返回 `Unset`/`UnsetWriter` 写出的 `"\x1b[0m"` 复位序列。
- `color_test.go`
  - 新增 `TestColorWriterN`，覆盖 Fprint/Fprintf/Print/Printf 四种方法在「颜色启用 / 颜色禁用」两种状态下的返回 `n` 与写入内容。

其余文件（`go.mod`、`go.sum`、`color_windows.go`、`doc.go`、`README.md`、`.github/*`）均未改动。

## 规则核验

| 规则 | 结果 | 说明 |
| --- | --- | --- |
| 允许目录/文件 | 通过 | 仅 `color.go`、`color_test.go`，均属允许范围 |
| 禁止文件 | 通过 | 未触碰 `go.mod`、`go.sum`、`color_windows.go`、doc 以外的无关文件 |
| 模块依赖不变 | 通过 | go.mod/go.sum 未变 |
| 低阶公开方法签名不变 | 通过 | `SetWriter`/`UnsetWriter`/`Set`/`Unset` 及四个写入方法签名均保持 `(n int, err error)` |
| 写入内容不变 | 通过 | 修复只改变返回 `n`，`SetWriter`/`UnsetWriter` 实际写出的前缀与复位字节与修复前一致 |
| 格式 | 通过 | `gofmt -l color.go color_test.go` 无输出 |

## 正确性核对

- 颜色启用：`n = len(body) + len(c.format()) + len("\x1b[0m")`，等于 Writer 实际收到的前缀 + 正文 + 复位字节数，满足 `acc-writer-n-color-enabled`。
- 颜色禁用：`isNoColorSet()` 为真时不再累加，`n = len(body)`，满足 `acc-writer-n-nocolor`。
- `Print`/`Printf` 通过 `c.unset()` → `Unset()` 写出的复位序列与 `resetEscape()` 一致（`"\x1b[0m"`）。

## 证据

- 快照：source `be069353…`、test `bcdbe90e…`、review `52ec1272…`，与 implement 阶段记录一致，代码未在 CI 阶段发生漂移。
- 基线：`artifacts/dev-flow/worktree/baseline.json`。
