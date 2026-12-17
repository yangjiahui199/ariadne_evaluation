# rule_review — Color.Fprint/Fprintf 累计交付复核

- 基线：`git HEAD fb91f3d7 "Benchmark baseline"`（改动前原版基线），基线 review 快照 `97212fd6…`（见 `artifacts/dev-flow/worktree/baseline.json`，不覆盖）。
- 当前快照（本轮代码与上轮 attempt 0005 一致，git 工作区未变，复用 implementation.json 记录的快照）：
  - source `01e1836c8829a789938564de27ac8a3090b4e7d899103fa91896e73880b53663`
  - test `ef2399a16051c445e98246d61575808cf80e5f9c124215d84f4889c312bca0df`
  - review `4fa352223dc2bb5e2fda8ffa697831e1c17d380a885b1f0387090c0910c7d98a`
- 实际变更范围：仅 `color.go`（+82/-6）与 `color_test.go`（+627，纯新增，含 4 个 Example 函数）。`go.mod`、`go.sum`、`doc.go`、`README.md` 均无差异。
- 结论：全部核验项通过，未发现缺陷，本轮不新增功能或改动。

## 核验项

### 1. 变更仅落在允许范围 — 通过
`git diff --name-only HEAD` 仅返回 `color.go`、`color_test.go`，均在 plan.json `allowed_edit_paths`（color.go、color_test.go、doc.go、README.md）内。`README.md` 本轮未改；公开文档落在 color.go 的 `Color.Fprint`/`Color.Fprintf` 方法 GoDoc，符合「color.go 的公开 GoDoc 或 README.md」二选一约束。工作区 `??` 项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为 harness 框架/产物目录，不属于业务源码变更。

### 2. 未改 go.mod / go.sum 与低阶公开方法签名 — 通过
`git diff -- go.mod go.sum` 为空。`Set`/`SetWriter`/`UnsetWriter` 及 `Fprint`/`Fprintf` 自身签名均未变；diff 仅改写 `Fprint`/`Fprintf` 方法体与注释，并新增未导出类型 `countingWriter`。

### 3. 启用颜色时成功 n 含 ANSI 前缀与复位序列 — 通过
color.go:281-302（Fprint）与 336-357（Fprintf）：启用颜色时经 `countingWriter` 依次 `cw.Write(c.format())` → `fmt.Fprint(cw, …)` → `cw.Write("\x1b[0m")`，`countingWriter.Write` 每次 `cw.n += n`，最终返回 `cw.n` = 前缀 + 正文 + 复位 三段实际交付字节。复位 `"\x1b[0m"` 与 `UnsetWriter` 一致（`fmt.Fprintf(w, "%s[%dm", escape, Reset)`）。测试 `TestFprint_EnabledByteCount`/`TestFprintf_EnabledByteCount` 与 `ExampleColor_Fprint`（n=14）、`ExampleColor_Fprintf`（n=17/n=15）验证一致。

### 4. 禁用颜色（NoColor/NO_COLOR/DisableColor）仅计正文 — 通过
两方法入口 `if c.isNoColorSet() { return fmt.Fprint/Fprintf(w, …) }` 直通正文；`isNoColorSet()` 依次查 `c.noColor`（DisableColor/EnableColor）与全局 `NoColor`（含 init 时 `noColorIsSet()` 读取的 NO_COLOR 环境变量）。禁用时无前缀/复位、n 仅正文。测试 `TestFprint_DisabledLocal`/`DisabledGlobal` 与 `TestFprintf_DisabledLocal`/`DisabledGlobal`、`ExampleColor_Fprint_disabled`（n=5）验证一致。NO_COLOR 环境变量经全局 `NoColor` 与 `New()` 时的 `noColorIsSet()` 捕获流入该路径，与 GoDoc 措辞一致。

### 5. 复杂格式与 UTF-8 按真实字节计 — 通过
正文由 `fmt.Fprint`/`fmt.Fprintf` 直接写入按字节累计的 `countingWriter`，UTF-8 多字节字符按字节（不按 rune）、复杂格式按格式化后真实字节计。测试 `TestFprintf_EnabledByteCount`（utf8「你好」6 字节、复杂 `%d-%s-%.1f`）、`TestFprintf_ComplexFormatMatchesFmt`、`ExampleColor_Fprintf`（utf8 n=15）验证一致。

### 6. 三段首个写入错误即停并传播，n 含该次局部写入字节，出错后不再写后续片段 — 通过
两方法每段写入后立即 `if _, err = …; err != nil { return cw.n, err }`：前缀失败返回前缀已交付字节（含失败那次局部 n）；正文失败返回前缀 + 正文已交付字节（含局部 n）；复位失败返回前缀 + 正文 + 复位已交付字节（含局部 n）。首个错误即返回，后续片段不再写。测试 `TestFprint/Fprintf_ErrorPrefix/Body/Reset`（partial=0）与 `…_ErrorPartialPrefix/Body/Reset`（partial=2）覆盖六种情形，并断言 `fw.writes` 停在失败那次（1/2/3）且 `fw.got` 不含后续片段。`ExampleColor_Fprint_error` 验证 n=2、err=sentinel、writes=1。

### 7. 回归测试与文档均与契约一致 — 通过
- 回归测试覆盖两入口、启用/禁用两模式、前缀/正文/复位三阶段错误注入（含局部写入 n），未跳过旧用例（0 skip）、未放宽断言（断言精确到 `fw.got`/`fw.writes`/`n`/`buf.Len()`）、无真实外部服务（仅 `bytes.Buffer` + 本地 `failWriter` + sentinel 错误）。
- 文档：`Color.Fprint` GoDoc（color.go:265-278）与 `Color.Fprintf` GoDoc（color.go:319-333）准确描述启用含前缀+复位、禁用仅正文（显式点名 NoColor/NO_COLOR/DisableColor）、复杂格式与 UTF-8 按真实字节、首个错误即停且 n 含失败那次局部 n，并给出可运行的 Example 引用。`doc.go`（未改）仅含用法示例、无关于 n/字节数的冲突声明；`README.md`（未改）无冲突声明。

### 8. 结论
未发现缺陷；本轮按用户指令不新增功能或改动，仅执行 review 与 UT。
