# Rule Review — Color.Fprintf 写入字节计数修复

## 审查对象

工作区实际变更（`git diff`）：

- `color.go`（修改）：`Color.Fprintf` 返回计数逻辑接入 `countingWriter`、`countingWriter` 的 GoDoc 更新（说明同时用于 Fprint 与 Fprintf）、公开 `Fprintf` GoDoc 更新。
- `color_test.go`（修改）：新增 `TestColor_Fprintf_BytesCount`（第 611 行起），并引入 `unicode/utf8` import。

`git diff --name-only` 仅返回 `color.go`、`color_test.go`。`go.mod`、`go.sum` 无变更。

## 逐项核对结论

### 1. 颜色启用时 n == ANSI 前缀 + 格式化正文 + 复位序列（`\x1b[0m`）的真实字节和

通过。

`Fprintf` 将底层 `w` 包进 `countingWriter`：

1. `c.SetWriter(cw)`：颜色启用时向 `cw` 写入前缀 `c.format()`（如 `\x1b[31m`），经 `countingWriter.Write` 累加。
2. `fmt.Fprintf(cw, format, a...)`：格式化正文写入 `cw`，经 `countingWriter.Write` 累加。
3. defer 中 `c.UnsetWriter(cw)`：颜色启用时向 `cw` 写入复位序列 `\x1b[0m`（`UnsetWriter` 内部 `fmt.Fprintf(w, "%s[%dm", escape, Reset)`，`Reset==0`），经 `countingWriter.Write` 累加；随后 `n = cw.n` 覆盖 `fmt.Fprintf` 的返回值。

因此颜色启用时 `n` 等于前缀 + 正文 + 复位序列真实写入字节之和。前缀内容与复位序列与修复前完全一致（前缀为 `c.format()`，复位为通用 `\x1b[0m`），不改变输出内容。

### 2. 颜色禁用时 n 只计格式化正文

通过。

`SetWriter`/`UnsetWriter` 在 `c.isNoColorSet()` 为真时早退，不向 `cw` 写入任何字节；`cw.n` 只累计 `fmt.Fprintf` 的正文字节。禁用路径与修复前一致（无 ANSI 序列，`n == len(正文)`）。

### 3. 复杂格式串与 UTF-8 一律按实际写出的字节计数，格式化内容与语义不变

通过。

- 计数来源是 `countingWriter.Write(p []byte)` 中 `cw.w.Write(p)` 返回的 `n`（字节数），不是 `len([]rune(...))` 或 `utf8.RuneCountInString`。`fmt.Fprintf` 按字节写出格式化结果，多字节 UTF-8（如 `é`=2B、`世`/`界`=3B）与宽度/精度格式（`%05.2f`）均按实际字节计入。
- 正文仍由 `fmt.Fprintf(cw, format, a...)` 生成，仅目标 writer 由 `w` 换成透明代理 `cw`（`cw.w` 即原 `w`），格式化内容与语义不变。

### 4. 新增测试覆盖完整（REQ 对应的验收场景）

通过。

`TestColor_Fprintf_BytesCount`（`color_test.go:611`）共 5 个子用例，覆盖：

- 启用（EnableColor）：`n == len(前缀+正文+复位)`，且 `buf` 内容一致。
- 启用复杂格式（宽度/精度 `%05.2f %d %s`）：`n == len(want)`，`buf == want`。
- 启用 UTF-8 多字节（`"héllo 世界"`）：`n == len(want)`（字节数），`buf == want`，并用 `checkRunes` 守卫确认字节数 != 符文数，防止用例退化为纯 ASCII 而失去多字节验证意义。
- 禁用（DisableColor）：`n == len(正文)`，`buf == 正文`。
- 禁用（全局 NoColor）：`n == len(正文)`，`buf == 正文`。

每个子用例同时断言返回 `n` 与写出内容 `buf`，覆盖“计数正确”与“格式化内容保持不变”两个维度。

### 5. 低阶公开方法签名未变

通过。

- `Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` 签名未变。
- `SetWriter(w io.Writer) *Color`、`UnsetWriter(w io.Writer)` 签名未变。
- 新增 `countingWriter` 及其 `Write` 方法均为未导出，不构成公开 API 变更。

### 6. 模块依赖未变

通过。

`go.mod`、`go.sum` 与基线 SHA-256 完全一致（见 review manifest：`go.mod`=`e533940b...`、`go.sum`=`0464c362...`，与 `baseline.json` 相同），未改动依赖。

### 7. 变更范围仅限允许文件

通过。

- 允许修改：`color.go`（写入方法）、`color_test.go`（相关测试）、`doc.go`、`README.md`。
- 实际改动仅 `color.go`（`Fprintf` 写入方法 + GoDoc + 未导出辅助类型 GoDoc）与 `color_test.go`（新测试 + import）。
- `doc.go`、`README.md`、`color_windows.go`、`go.mod`、`go.sum`、`.github/**` 均未改动。

### 8. 返回语义与错误处理无回归

`Fprintf` 的 `err` 仍取自 `fmt.Fprintf(cw, ...)`（正文写入错误）；defer 只覆盖 `n`，不覆盖 `err`。前缀/复位写入错误被忽略这一点与修复前 `Fprintf` 的既有行为一致，未引入回归。

## 结论

规则审查通过：`Color.Fprintf` 已接入 `countingWriter`，颜色启用时 `n` 为前缀+正文+复位真实字节和，禁用时只计正文；复杂格式与 UTF-8 按实际写出字节计数且内容不变；测试覆盖启用/禁用、复杂格式、UTF-8 与内容一致性；依赖未改、低阶公开签名未改、变更范围符合计划，且无无关行为回归。
