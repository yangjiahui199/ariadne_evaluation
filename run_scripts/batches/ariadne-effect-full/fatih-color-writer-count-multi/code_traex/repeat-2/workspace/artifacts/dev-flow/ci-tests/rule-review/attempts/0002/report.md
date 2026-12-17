# Rule Review — ci_test（本轮：Fprintf 相同字节计数）

## 结论

通过。实际变更仅涉及 `color.go`（写入方法）与 `color_test.go`（相关测试），全部落在任务允许范围内；无禁止文件、无依赖变更、无低阶公开方法签名变更；`Color.Fprintf` 返回的 `n` 按字节计（复杂格式与 UTF-8 多字节内容均不按符文数），且格式化内容保持不变。

## 变更清单（相对基线 git HEAD ae461843）

仅两个业务文件被修改：

- `color.go`
  - `Fprint` / `Fprintf` / `Print` / `Printf`：颜色启用时在返回的 `n` 上累加 `len(c.format()) + len(resetEscape())`（即 ANSI 前缀 + 复位序列字节数）；颜色禁用时 `n` 仅等于正文字节数。实际写入字节不变。
  - 新增未导出辅助函数 `resetEscape()`，返回 `Unset`/`UnsetWriter` 写出的 `"\x1b[0m"` 复位序列。
- `color_test.go`
  - 新增 `TestColorWriterN`：覆盖 Fprint/Fprintf/Print/Printf 四种方法在「颜色启用 / 颜色禁用」两种状态下的返回 `n` 与写入内容。
  - 新增 `TestColorFprintfByteCount`：覆盖 `Color.Fprintf` 的复杂格式串（多 verb、宽度/精度、`%q`/`%x`/`%v`）与 UTF-8 多字节参数（`"世界"`=2 符文/6 字节、`"😀"`=1 符文/4 字节），断言返回 `n` 按字节计且写入内容保留。

其余文件（`go.mod`、`go.sum`、`color_windows.go`、`doc.go`、`README.md`、`.github/*`）均未改动。

## 规则核验

| 规则 | 结果 | 说明 |
| --- | --- | --- |
| 允许目录/文件 | 通过 | 仅 `color.go`、`color_test.go`，均属允许范围 |
| 禁止文件 | 通过 | 未触碰 `go.mod`、`go.sum`、`color_windows.go`、doc 以外的无关文件 |
| 模块依赖不变 | 通过 | go.mod/go.sum 未变 |
| 低阶公开方法签名不变 | 通过 | `SetWriter`/`UnsetWriter`/`Set`/`Unset` 及四个写入方法签名均保持 `(n int, err error)` |
| 写入内容不变 | 通过 | 修复只改变返回 `n`，`SetWriter`/`UnsetWriter` 实际写出的前缀与复位字节与修复前一致 |
| 格式 | 通过 | `gofmt -l color.go color_test.go` 无输出；`go vet ./...` 退出码 0 |

## 正确性核对（本轮重点：Fprintf 字节计数）

- `fmt.Fprintf(w, format, a...)` 的返回值即为实际写出的**字节数**（Go 标准库语义，按字节计而非符文数）；`len(c.format())` 与 `len(resetEscape())` 均为字节长度。因此颜色启用时 `n = len(body) + len(prefix) + len(reset)`，等于 Writer 实际收到的总字节数。
- UTF-8：`"世界"` 为 6 字节、`"😀"` 为 4 字节；实现直接使用 `fmt.Fprintf` 返回字节数 + 前缀/复位字节数，不使用 `utf8.RuneCountInString`，故满足按字节计、不按字符数。
- 颜色禁用：`isNoColorSet()` 为真时 `SetWriter`/`UnsetWriter` 提前返回、不写任何转义字节，`n = len(body)`，满足 `acc-writer-n-nocolor`。
- 内容保留：写入路径仍为 `SetWriter`（前缀）+ `fmt.Fprintf`（正文）+ `UnsetWriter`（复位），仅返回值 `n` 变化，满足 `acc-fprintf-content-preserved`。

## 证据

- 快照：source `be069353…`、test `74bec787…`、review `12d00462…`，与 implement 阶段当前记录一致，代码未在 CI 阶段发生漂移。
- 基线：`artifacts/dev-flow/worktree/baseline.json`（review_snapshot `97212fd6…`）；基线到当前的差异仅为 `color.go` 与 `color_test.go` 两个文件。
