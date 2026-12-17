# rule_review — Fprint 成功字节数修复的本地 review

- 基线：`git diff -- color.go color_test.go`（HEAD fb91f3d7 "Benchmark baseline" 为改动前基线）。
- 实际变更范围：仅 `color.go`（+46/-3）与 `color_test.go`（+237）。`go.mod`、`go.sum` 无差异。
- 结论：全部核验项通过。

## 核验项

### 1. 启用颜色时 n 计入 ANSI 前缀与复位序列 — 通过
实现（`color.go:277-298`）用私有 `countingWriter` 包裹 `w`，依次写入：
1. 前缀 `c.format()`（`cw.Write([]byte(c.format()))`）
2. 正文 `fmt.Fprint(cw, a...)`
3. 复位 `cw.Write([]byte("\x1b[0m"))`

`countingWriter.Write`（`color.go:255-259`）在每次写后 `cw.n += n` 累计实际交付字节；成功路径 `return cw.n, nil`。因此启用颜色时 n == 前缀 + 正文 + 复位 全部实际字节数，不再丢弃前缀与复位字节。

### 2. 禁用颜色只计正文 — 通过
`color.go:278-280`：`if c.isNoColorSet() { return fmt.Fprint(w, a...) }` 直通，n 仅正文字节，不写任何 ANSI 序列（与原 `SetWriter/UnsetWriter` 在 noColor 下空操作的行为一致）。

### 3. err/n 一致（首个错误即停、n 为累计实际已写字节、含失败那次局部 n）— 通过
三块写入后各自检查 `err != nil`，出错立即 `return cw.n, err` 并停止后续片段：
- 前缀失败 → 返回 `cw.n`（含前缀失败那次局部 n），不写正文与复位。
- 正文失败 → 返回前缀字节 + 正文失败那次局部 n，不写复位。
- 复位失败 → 返回前缀 + 正文 + 复位失败那次局部 n。

`cw.n` 始终累计 `cw.w.Write` 返回的 n（含部分写入 k>0），故 n 与实际交付字节一致，err 如实传播首个错误。不再复用忽略错误的 `SetWriter/UnsetWriter`。

### 4. 复位仍为 "\x1b[0m" — 通过
复位写的是字面量 `"\x1b[0m"`（4 字节），与 `UnsetWriter`（`color.go:238`，`fmt.Fprintf(w, "%s[%dm", escape, Reset)` = `"\x1b[0m"`）完全一致，未改用 `unformat()` 的按属性复位。

### 5. 不改低阶公开方法签名 — 通过
diff 仅改动 `Fprint` 方法体并新增未导出类型 `countingWriter`。`SetWriter`、`UnsetWriter`、`Set`、`Unset` 与 `Fprint` 自身签名 `func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error)` 均未变。

### 6. 不改模块依赖 — 通过
`git diff -- go.mod go.sum` 为空；`git status` 仅 `color.go`、`color_test.go` 修改。依赖保持 `go-colorable`、`go-isatty`、`golang.org/x/sys` 不变。

### 7. 变更范围与行为保持 — 通过
- 改动仅落于 `allowed_edit_paths`（color.go、color_test.go）内。
- 成功路径输出内容/顺序保持「前缀 + 正文 + 复位」；禁用颜色仍只输出正文。
- 新增测试仅用内存 `bytes.Buffer` 与本地 `failWriter` + 哨兵错误，无真实外部服务；无 `t.Skip`/`Short` 门控/删除旧用例。

### 8. 新增测试与验收点对齐 — 通过
`color_test.go` 新增 `TestFprint_EnabledByteCount`（单/多属性/非字符串操作数，断言 n==len(want) 且 n==buf.Len()）、`TestFprint_DisabledLocal`、`TestFprint_DisabledGlobal`、`TestFprint_ErrorPrefix/Body/Reset/PartialPrefix`、`TestFprint_DisabledBodyError`，覆盖 plan.json 的 acc-fprint-* 全部 11 条字节/错误验收点；全局 `NoColor` 改动均用 `t.Cleanup` 恢复。
