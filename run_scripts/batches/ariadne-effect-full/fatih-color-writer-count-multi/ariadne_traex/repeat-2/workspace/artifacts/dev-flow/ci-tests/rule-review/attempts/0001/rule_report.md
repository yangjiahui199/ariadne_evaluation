# Rule Review — Color.Fprint 写入字节计数修复

## 审查对象

工作区实际变更（`git diff`）：

- `color.go`（修改）：`Color.Fprint` 返回计数逻辑、新增未导出类型 `countingWriter`、公开 GoDoc 更新。
- `color_test.go`（修改）：新增 `TestColor_Fprint_BytesCount`（第 539 行起）。

其余文件无变更。`git diff --name-only` 仅返回 `color.go`、`color_test.go`。

## 逐项核对结论

### 1. 颜色启用时 n == 前缀 + 正文 + 复位（REQ-1 / AC-1、AC-2）

通过。

`Fprint` 现在将底层 `w` 包进 `countingWriter`，前缀（`SetWriter`→`c.format()`）、正文（`fmt.Fprint(cw, ...)`）、复位（`UnsetWriter`→`"\x1b[0m"`）都经过 `countingWriter.Write`，其累加 `cw.n` 为 Writer 实际收到的字节数；defer 中 `n = cw.n` 后覆盖 `fmt.Fprint` 的返回值。因此启用颜色时 `n` 等于全部真实写入字节。

- 单参数 `FgRed` + `"hello"`：`\x1b[31m`(5) + `hello`(5) + `\x1b[0m`(4) = 14，与 `len("\x1b[31mhello\x1b[0m")` 一致。
- 多属性多参数 `FgRed+Bold` + `"a",1,"b"`：`\x1b[31;1m`(7) + `a1b`(3) + `\x1b[0m`(4) = 14，与 `len("\x1b[31;1ma1b\x1b[0m")` 一致，字节序列与修复前 `SetWriter/UnsetWriter` 写法完全一致（前缀为 `c.format()`，复位为通用 `\x1b[0m`）。

### 2. 颜色禁用时 n 只计正文（REQ-2 / AC-3）

通过。

`SetWriter`/`UnsetWriter` 在 `c.isNoColorSet()` 为真时早退，不向 `countingWriter` 写入任何字节；`cw.n` 只累计 `fmt.Fprint` 的正文。禁用路径行为与修复前一致（无 ANSI 序列，`n == len(正文)`）。

### 3. 低阶公开方法签名未变（REQ-4 / AC-5）

通过。

- `Fprint(w io.Writer, a ...interface{}) (n int, err error)` 签名未变。
- `SetWriter(w io.Writer) *Color`、`UnsetWriter(w io.Writer)` 签名未变。
- 新增的 `countingWriter` 及其 `Write` 方法均为未导出，不构成公开 API 变更。

### 4. 模块依赖未变（REQ-4 / AC-5）

通过。

`go.mod`、`go.sum` 与基线（HEAD）SHA-256 完全一致，未改动依赖。

### 5. 变更范围仅限允许文件（REQ-4 / AC-5）

通过。

- 允许修改：`color.go`（写入方法）、`color_test.go`（相关测试）、`doc.go`、`README.md`。
- 实际改动仅 `color.go`（`Fprint` 写入方法 + GoDoc + 未导出辅助类型）与 `color_test.go`（新测试）。
- `doc.go`、`README.md`、`color_windows.go`、`go.mod`、`go.sum`、`.github/**` 均未改动。

### 6. 返回语义与错误处理

`Fprint` 的 `err` 仍取自 `fmt.Fprint(cw, ...)`（正文写入错误）；defer 只覆盖 `n`，不覆盖 `err`。前缀/复位写入错误被忽略这一点与修复前 `Fprint`/`Fprintf` 的既有行为一致，未引入回归。

## 结论

规则审查通过：计数语义正确、依赖未改、低阶公开签名未改、改动范围符合计划，且未改不相关行为。
