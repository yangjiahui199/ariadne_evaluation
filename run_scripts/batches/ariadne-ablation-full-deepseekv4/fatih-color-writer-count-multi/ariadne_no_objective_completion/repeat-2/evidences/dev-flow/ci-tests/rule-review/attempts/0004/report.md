# rule_review — Fprint/Fprintf 错误传播回归（前缀/正文/复位部分写入错误注入）本地 review

- 基线：`git HEAD fb91f3d7 "Benchmark baseline"`（改动前原版基线），基线 review 快照 `97212fd6…`（见 `artifacts/dev-flow/worktree/baseline.json`，不覆盖）。
- 当前快照（本轮现场重算，与实现产物 implementation.json 一致）：
  - source `f7f31fa5fe962df279cc5a835ec9f9b06873fe9314f4c32545fd2e3523ace722`
  - test `b6bb8eddbd20d3eb28303f03da65b2de45e531645192bc4f589a41bac5bc2942`
  - review `3a2e71ef1f92ede86b1a9b24429291238f9d8e931f5850dc8cbf9515ba6c1ea7`
- 实际变更范围：仅 `color.go`（+81/-6）与 `color_test.go`（+553，纯新增）。`go.mod`、`go.sum` 无差异。
- 结论：全部核验项通过。

## 核验项

### 1. 变更仅落在允许范围 — 通过
`git diff --name-only HEAD` 仅返回 `color.go`、`color_test.go`，均在 plan.json `allowed_edit_paths`（color.go、color_test.go、doc.go、README.md）内。未改动 `color_windows.go`、`doc.go`、`README.md`、`LICENSE.md`、`.github/*`、`go.mod`、`go.sum` 等任何未授权文件。工作区其余 `??` 项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为 harness 框架/产物目录，不属于业务源码变更。

### 2. 未改 go.mod / go.sum — 通过
`git diff -- go.mod go.sum` 为空；`go.mod` 仍为 `module github.com/fatih/color`，依赖保持 `go-colorable`、`go-isatty`、`golang.org/x/sys` 不变，`go.sum` 无增删。

### 3. 未改低阶公开方法签名（含 Fprint/Fprintf 自身签名）— 通过
diff 仅改写 `Fprint`/`Fprintf` 方法体并新增未导出类型 `countingWriter`（其 `Write` 为唯一新增 func 签名，属私有辅助）。签名均保持：
- `func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error)`
- `func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)`
- `Set`、`unset`、`SetWriter`、`UnsetWriter`、`Add`、`Print`、`Printf`、`Fprintln`、`Println`、`Sprint`、`Sprintln`、`Sprintf` 等均未改动，`SetWriter`/`UnsetWriter`/`Set`/`Unset` 签名与行为保持原样。

### 4. 首个写入错误即停并传播，n 为累计真实字节（含失败那次局部 n）— 通过
`Fprint`（color.go:277-298）与 `Fprintf`（color.go:329-350）均用 `countingWriter` 包裹 `w`，依次写前缀 `c.format()`、正文、复位 `"\x1b[0m"`，每块写入后检查 `err != nil`：
- 前缀失败 → 立即返回，不写正文与复位；
- 正文失败 → 立即返回，不写复位；
- 复位失败 → 前缀+正文已计入后返回该错误。

`countingWriter.Write`（color.go:255-259）在每次 `w.Write` 后 `cw.n += n` 累计实际交付字节，`n` 含写入失败时 `io.Writer` 仍可能报告的部分字节（partial write）。成功路径 `return cw.n, nil`。因此 n 恒等于截至并含首个失败那次局部写入为止累计交付的真实字节数，出错后不再写后续片段。

### 5. 启用颜色时 n 计入 ANSI 前缀与复位序列 — 通过
前缀写 `[]byte(c.format())`、复位写字面量 `"\x1b[0m"`（4 字节），与 `UnsetWriter`（color.go:238，`fmt.Fprintf(w, "%s[%dm", escape, Reset)`）语义一致，n == 前缀 + 正文 + 复位全部实收字节。

### 6. 禁用颜色只计正文 — 通过
两方法开头 `if c.isNoColorSet() { return fmt.Fprint(w, a...) }` / `return fmt.Fprintf(w, format, a...)` 直通，n 仅正文字节，无任何 ANSI 序列。

### 7. 复杂格式与 UTF-8 按真实字节计 — 通过
正文由 `fmt.Fprintf(cw, format, a...)` 直接写入按字节累计的 `countingWriter`，UTF-8 多字节字符按字节计（不按 rune），复杂格式按格式化后真实字节计，格式化输出内容由 `TestFprintf_ComplexFormatMatchesFmt` 显式对照 `fmt.Fprintf` 验证。

### 8. 新增测试合规（覆盖三阶段部分写入错误注入）— 通过
color_test.go 仅新增（+553 行，0 删除）`TestFprint_*` / `TestFprintf_*` 系列用例。故障 `failWriter` 可在第 1/2/3 次 `Write` 返回部分字节（`partial=k`）并携带 sentinel 错误，分别对应前缀/正文/复位三段写入；覆盖：
- 前缀：`TestFprint/Fprintf_ErrorPrefix`、`ErrorPartialPrefix`；
- 正文：`TestFprint/Fprintf_ErrorBody`、`ErrorPartialBody`；
- 复位：`TestFprint/Fprintf_ErrorReset`、`ErrorPartialReset`；
- 禁用颜色正文错误：`TestFprint/Fprintf_DisabledBodyError`；
- 启用/禁用成功字节计数与 UTF-8/复杂格式。

仅用内存 `bytes.Buffer` 与本地 `failWriter` + 哨兵错误；无 `t.Skip`/`t.Skipf`、无 `testing.Short()` 门控、无构建标签门控、无真实外部服务；未重命名/删除/削弱任何旧用例。全局 `NoColor` 改动均用 `t.Cleanup` 恢复。

### 9. 测试与验收点对齐 — 通过
覆盖 plan.json 全部 Fprint/Fprintf 验收点：字节计数、禁用颜色、err/n 一致、UTF-8/复杂格式、公开 GoDoc 措辞，以及 req-regression-tests 要求的前缀/正文/复位三阶段部分写入错误注入（故障 Writer 第 1/2/3 次 Write 分别返回部分字节并携带 sentinel 错误）。

### 10. 基线 review 快照未变 — 通过
`dev_sim snapshot . --exclude artifacts --exclude .dev_sim_data --exclude .ariadne --exclude .claude --exclude .codex --exclude .trae` 重算得 `3a2e71ef…`，与实现产物记录一致；基线 `97212fd6…` 未被覆盖。
