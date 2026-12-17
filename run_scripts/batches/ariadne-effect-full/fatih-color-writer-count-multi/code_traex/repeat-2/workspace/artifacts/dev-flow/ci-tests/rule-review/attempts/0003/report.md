# Rule Review — ci_test（本轮：按第一个写入错误停止并返回累计字节）

## 结论

通过。实际变更仅涉及 `color.go`（写入方法）与 `color_test.go`（相关测试），全部落在任务允许范围内；无禁止文件、无依赖变更、无低阶公开方法签名变更。四个写入方法（Fprint/Fprintf/Print/Printf）按「前缀 → 正文 → 复位」逐段显式写入并逐段检查错误：任一段落返回错误即停止，返回累计 `n`（含失败段落的局部 `n`）与第一处错误，出错后不再写后续片段；颜色禁用时只写正文并按同样规则传播正文错误。

## 变更清单（相对基线 git HEAD ae461843）

仅两个业务文件被修改：

- `color.go`
  - `Fprint` / `Fprintf`（显式 `io.Writer w`）与 `Print` / `Printf`（全局 `Output`）：颜色禁用时仅写正文并返回其 `(n, err)`；颜色启用时改为显式顺序写入前缀 `c.format()`、正文 `fmt.Fprint`/`fmt.Fprintf`、复位 `resetEscape()`，逐段检查错误并累加 `n`，任何一段出错立即返回累计 `n` 与该错误，不再写后续片段（正文出错后不再写复位，前缀出错后不再写正文与复位）。成功路径 `n == len(prefix) + len(body) + len(reset)`，写入字节不变。
  - 新增未导出辅助函数 `resetEscape()`，返回与 `Unset`/`UnsetWriter` 相同的 `"\x1b[0m"` 复位序列。
  - `SetWriter`/`UnsetWriter`/`Set`/`Unset` 等低阶公开方法及其签名保持不变。
- `color_test.go`
  - 新增 `failingWriter`（接受至多 `failAt` 字节后失败，失败那次写入可返回部分 `n`）与哨兵错误 `errFail`。
  - 新增 `TestColorWriterErrorPropagation`：覆盖 Fprint/Fprintf（显式 writer）与 Print/Printf（Output 重定向）在前缀失败、正文失败、复位失败、颜色禁用正文失败四种场景下，返回累计 `n`（含失败片段的局部 `n`）、第一处错误 `errFail`，且失败后不再写后续片段。
  - 既有 `TestColorWriterN`、`TestColorFprintfByteCount` 保持通过，覆盖成功路径 `n` 与字节计数。

其余文件（`go.mod`、`go.sum`、`color_windows.go`、`doc.go`、`README.md`、`.github/*`）均未改动。

## 规则核验

| 规则 | 结果 | 说明 |
| --- | --- | --- |
| 允许目录/文件 | 通过 | 仅 `color.go`、`color_test.go`，均属允许范围 |
| 禁止文件 | 通过 | 未触碰 `go.mod`、`go.sum`、`color_windows.go`、`doc.go` 等无关文件 |
| 模块依赖不变 | 通过 | go.mod/go.sum 未变 |
| 低阶公开方法签名不变 | 通过 | `SetWriter`/`UnsetWriter`/`Set`/`Unset` 及四个写入方法签名均保持 `(n int, err error)` |
| 成功路径写入字节不变 | 通过 | 成功时写入仍为 `prefix + body + reset`（启用）或 `body`（禁用），仅返回值 `n` 与错误路径改变 |
| 格式 | 通过 | `gofmt -l color.go color_test.go` 无输出；`go vet ./...` 退出码 0 |

## 正确性核对（本轮重点：错误传播与累计 n）

- 前缀/正文/复位的局部写入各自调用 `fmt.Fprint`/`fmt.Fprintf`，其返回 `(n, err)` 由标准库给出，`n` 为实际写出的字节数（部分失败时也是已写出的字节数）。实现将各段 `n` 累加，任何一段 `err != nil` 时立即返回累计 `n` 与该错误，因此返回 `n` 含失败段落报告的局部字节数。
- 错误路径不再依赖 `defer c.UnsetWriter(w)` / `defer c.unset()`，因此正文或前缀出错后不会补写复位，满足「出现错误后不再写后续片段」。
- 颜色禁用（`isNoColorSet()` 为真）时直接 `return fmt.Fprint/Fprintf(...)` 只写正文，正文错误同样直接传播，且不写任何转义序列。
- `resetEscape()` 输出与 `Unset`/`UnsetWriter` 写出的 `"\x1b[0m"` 完全一致，成功路径字节与历史行为一致。
- 成功路径 `n` 语义（`req-writer-n-count`、`req-fprintf-byte-count`）保持不变。

## 证据

- 快照：source `8aeada66…`、test `44128a83…`、review `c4cba2b8…`，与 implement 阶段当前记录一致，代码未在 CI 阶段发生漂移。
- 基线：`artifacts/dev-flow/worktree/baseline.json`（review_snapshot `97212fd6…`）；基线到当前的差异仅为 `color.go` 与 `color_test.go` 两个文件（其余 8 个文件的 sha256 与基线逐项一致）。
