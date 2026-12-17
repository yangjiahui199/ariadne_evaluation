# rule_review — 完整 CI 轮（Color.Fprint/Fprintf 字节计数与首个写入错误即停契约）

- 基线：`git HEAD fb91f3d7 "Benchmark baseline"`（改动前原版基线），基线 review 快照 `97212fd6…`（`artifacts/dev-flow/worktree/baseline.json`，不覆盖）。
- 本轮快照（同一源码范围重算，排除编译产物/缓存/临时测试环境/报告，UTC 2026-12-05T09:39:17Z）：
  - source `01e1836c8829a789938564de27ac8a3090b4e7d899103fa91896e73880b53663`
  - test `ef2399a16051c445e98246d61575808cf80e5f9c124215d84f4889c312bca0df`
  - review `4fa352223dc2bb5e2fda8ffa697831e1c17d380a885b1f0387090c0910c7d98a`
  - 三者与 implementation.json / source.json 记录一致，确认候选源码自上一轮复核后未变。
- 实际变更范围：仅 `color.go`（+82/-6）与 `color_test.go`（+627，纯新增，含 4 个 Example 函数）。`go.mod`、`go.sum`、`doc.go`、`README.md` 均无差异。
- 结论：全部核验项通过，未发现缺陷；本轮为完整 CI，未新增功能或改动受评源码/测试/文档。

## 核验项

### 1. 变更仅落在允许范围 — 通过
`git diff --name-only HEAD` 仅返回 `color.go`、`color_test.go`，均在 plan.json `allowed_edit_paths`（color.go、color_test.go、doc.go、README.md）内。公开文档落在 color.go 的 `Color.Fprint`/`Color.Fprintf` 方法 GoDoc，符合「color.go 的公开 GoDoc 或 README.md」二选一约束。工作区 `??` 项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`.dev_sim_data/`）为 harness 框架/产物目录，不属于业务源码变更。

### 2. 未改 go.mod / go.sum 与低阶公开方法签名 — 通过
`git diff -- go.mod go.sum` 为空。`Set`/`SetWriter`/`UnsetWriter` 及 `Fprint`/`Fprintf` 自身签名均未变；diff 仅改写 `Fprint`/`Fprintf` 方法体与注释，并新增未导出类型 `countingWriter`。

### 3. 启用颜色时成功 n 含 ANSI 前缀与复位序列 — 通过
color.go:281-302（Fprint）与 336-357（Fprintf）：启用颜色时经 `countingWriter` 依次 `cw.Write(c.format())` → `fmt.Fprint/Fprintf(cw, …)` → `cw.Write("\x1b[0m")`，`countingWriter.Write` 每次 `cw.n += n`，最终返回 `cw.n` = 前缀 + 正文 + 复位 三段实际交付字节。复位 `"\x1b[0m"` 与 `UnsetWriter` 一致（`fmt.Fprintf(w, "%s[%dm", escape, Reset)`，Reset=0）。

### 4. 禁用颜色（NoColor/NO_COLOR/DisableColor）仅计正文 — 通过
两方法入口 `if c.isNoColorSet() { return fmt.Fprint/Fprintf(w, …) }` 直通正文；禁用时无前缀/复位、n 仅正文。

### 5. 复杂格式与 UTF-8 按真实字节计 — 通过
正文由 `fmt.Fprint`/`fmt.Fprintf` 直接写入按字节累计的 `countingWriter`，UTF-8 多字节字符按字节（不按 rune）、复杂格式按格式化后真实字节计。

### 6. 三段首个写入错误即停并传播，n 含该次局部写入字节，出错后不再写后续片段 — 通过
两方法每段写入后立即 `if _, err = …; err != nil { return cw.n, err }`：前缀失败返回前缀已交付字节（含失败那次局部 n）；正文失败返回前缀 + 正文已交付字节（含局部 n）；复位失败返回前缀 + 正文 + 复位已交付字节（含局部 n）。首个错误即返回，后续片段不再写。

### 7. 回归测试与文档均与契约一致 — 通过
- 回归测试覆盖两入口、启用/禁用两模式、前缀/正文/复位三阶段错误注入（含局部写入 n），未跳过旧用例（0 skip）、未放宽断言、无真实外部服务（仅 `bytes.Buffer` + 本地 `failWriter` + sentinel 错误）。
- 文档：`Color.Fprint` GoDoc（color.go:261-279）与 `Color.Fprintf` GoDoc（color.go:316-335）准确描述启用含前缀+复位、禁用仅正文、UTF-8/复杂格式按真实字节、首个错误即停且 n 含失败那次局部 n，并给出可运行的 Example 引用。

### 8. 结论
未发现缺陷。本轮不新增功能、不改动受评源码/测试/文档，仅执行完整 CI 的规则 review。
