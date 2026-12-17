# rule_review — Color.Fprint 与 Color.Fprintf 字节计数改动的本地 review

- 基线：`git HEAD fb91f3d7 "Benchmark baseline"`（改动前原版基线）。
- 当前快照：source `f7f31fa5…`、test `0ba80576…`、review `c955218c…`（与实现产物 implementation.json 一致，且经 `dev_sim snapshot` 现场重算逐项相等）。
- 实际变更范围：仅 `color.go`（+81/-3）与 `color_test.go`（+469）。`go.mod`、`go.sum` 无差异。
- 结论：全部核验项通过。

## 核验项

### 1. 变更仅落在允许范围 — 通过
`git diff --name-only HEAD` 仅返回 `color.go`、`color_test.go`，均在 plan.json `allowed_edit_paths`（color.go、color_test.go、doc.go、README.md）内。未改动 `color_windows.go`、`doc.go`、`README.md`、`LICENSE.md`、`.github/*` 等任何未授权文件。

### 2. 未改 go.mod / go.sum — 通过
`git diff -- go.mod go.sum` 为空；`git show HEAD:go.mod|sha256sum` 与 `git show HEAD:go.sum|sha256sum` 均与 worktree/baseline.json 中 manifest 一致。模块依赖保持 `go-colorable`、`go-isatty`、`golang.org/x/sys` 不变。

### 3. 未改低阶公开方法签名（含 Fprint/Fprintf 自身签名）— 通过
diff 仅改写 `Fprint`/`Fprintf` 方法体并新增未导出类型 `countingWriter`。签名均保持：
- `func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error)`
- `func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)`
- `SetWriter`、`UnsetWriter`、`Set`、`Unset` 未改动。

### 4. 启用颜色时 n 计入 ANSI 前缀与复位序列 — 通过
`Fprint`（color.go:277-298）与 `Fprintf`（color.go:329-350）均用 `countingWriter` 包裹 `w`，依次写：
1. 前缀 `cw.Write([]byte(c.format()))`
2. 正文 `fmt.Fprint(cw, a...)` / `fmt.Fprintf(cw, format, a...)`
3. 复位 `cw.Write([]byte("\x1b[0m"))`

`countingWriter.Write`（color.go:255-259）每次写后 `cw.n += n` 累计实际交付字节；成功路径 `return cw.n, nil`。因此 n == 前缀 + 正文 + 复位全部实收字节（n == buf.Len()）。

### 5. 禁用颜色只计正文 — 通过
两方法开头 `if c.isNoColorSet() { return fmt.Fprint(w, a...) }` / `return fmt.Fprintf(w, format, a...)` 直通，n 仅正文字节，无任何 ANSI 序列，与原 `SetWriter/UnsetWriter` 在 noColor 下空操作的行为一致。

### 6. err/n 一致（首个错误即停、n 含失败那次局部 n）— 通过
三块写入后各自检查 `err != nil`，出错立即 `return cw.n, err` 并停止后续片段。`cw.n` 累计 `cw.w.Write` 返回的 n（含部分写入 k>0），首个错误如实传播；不再复用忽略错误的 `SetWriter/UnsetWriter`。前缀失败→不写正文与复位；正文失败→不写复位；复位失败→前缀+正文已计入。

### 7. 复杂格式与 UTF-8 内容按真实字节计 — 通过
正文由 `fmt.Fprintf(cw, format, a...)` 直接写入按字节累计的 `countingWriter`，UTF-8 多字节字符按 UTF-8 字节计（不按 rune），复杂格式按格式化后真实字节计，格式化输出内容与 `fmt.Fprintf` 结果一致（由 `TestFprintf_ComplexFormatMatchesFmt` 显式对照 `fmt.Fprintf` 结果验证）。

### 8. 复位仍为 "\x1b[0m" — 通过
复位写的是字面量 `"\x1b[0m"`（4 字节），与 `UnsetWriter`（color.go:238，`fmt.Fprintf(w, "%s[%dm", escape, Reset)`）一致，未改用 `unformat()` 的按属性复位。

### 9. 新增测试合规（不跳过旧用例、无真实外部服务）— 通过
color_test.go 新增 Fprint/Fprintf 用例仅用内存 `bytes.Buffer` 与本地 `failWriter` + 哨兵错误 `errFprintSentinel`；无 `t.Skip`/`t.Skipf`、无构建标签门控、无 `Short()` 门控、无早期 return 跳过、未重命名/删除旧用例。全局 `NoColor` 改动均用 `t.Cleanup` 恢复。

### 10. 测试与验收点对齐 — 通过
覆盖 plan.json 全部 Fprint/Fprintf 验收点：acc-fprint-enabled-single/multi/operands/n-equals-written/disabled-local/disabled-global/error-prefix/body/reset/partial-n/disabled-body-error，以及 acc-fprintf-enabled-format/utf8/complex/n-equals-written/disabled-local/disabled-global/error-prefix/body/reset/partial-n/disabled-body-error 与 doc 验收点（公开 GoDoc 措辞与修复后行为一致）。
