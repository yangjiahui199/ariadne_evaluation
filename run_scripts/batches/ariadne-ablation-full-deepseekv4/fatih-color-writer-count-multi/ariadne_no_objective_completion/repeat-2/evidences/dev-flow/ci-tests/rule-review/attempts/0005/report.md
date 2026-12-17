# rule_review — Fprint/Fprintf 公开 GoDoc/README 新行为、边界与兼容示例 + Example 回归用例本地 review

- 基线：`git HEAD fb91f3d7 "Benchmark baseline"`（改动前原版基线），基线 review 快照 `97212fd6…`（见 `artifacts/dev-flow/worktree/baseline.json`，不覆盖）。
- 当前快照（本轮现场用 `dev_sim snapshot` 重算，与实现产物 implementation.json 一致）：
  - source `01e1836c8829a789938564de27ac8a3090b4e7d899103fa91896e73880b53663`
  - test `ef2399a16051c445e98246d61575808cf80e5f9c124215d84f4889c312bca0df`
  - review `4fa352223dc2bb5e2fda8ffa697831e1c17d380a885b1f0387090c0910c7d98a`
- 实际变更范围：仅 `color.go`（+82/-6）与 `color_test.go`（+627，纯新增，含 4 个 Example 函数）。`go.mod`、`go.sum` 无差异。
- 结论：全部核验项通过。

## 核验项

### 1. 变更仅落在允许范围 — 通过
`git diff --name-only HEAD` 仅返回 `color.go`、`color_test.go`，均在 plan.json `allowed_edit_paths`（color.go、color_test.go、doc.go、README.md）内。未改动 `color_windows.go`、`doc.go`、`README.md`、`LICENSE.md`、`.github/*`、`go.mod`、`go.sum` 等任何未授权文件。工作区其余 `??` 项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为 harness 框架/产物目录，不属于业务源码变更。README 本轮未改（公开文档落在 color.go 方法 GoDoc，符合「color.go 的公开 GoDoc 或 README.md」二选一约束）。

### 2. 未改 go.mod / go.sum — 通过
`git diff -- go.mod go.sum` 为空；`go.mod` 仍为 `module github.com/fatih/color`，依赖保持 `go-colorable`、`go-isatty`、`golang.org/x/sys` 不变，`go.sum` 无增删。

### 3. 未改低阶公开方法签名（含 Fprint/Fprintf 自身签名）— 通过
`grep` 确认签名保持：
- `func (c *Color) Set() *Color`（color.go:202）
- `func (c *Color) SetWriter(w io.Writer) *Color`（color.go:222）
- `func (c *Color) UnsetWriter(w io.Writer)`（color.go:233）
- `func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error)`（color.go:281）
- `func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)`（color.go:336）

diff 仅改写 `Fprint`/`Fprintf` 方法体与注释，并新增未导出类型 `countingWriter`（私有辅助）；`Set`/`SetWriter`/`UnsetWriter` 及其它写入方法均未改动。

### 4. Fprint 公开 GoDoc 与实现一致 — 通过
color.go:261-280 的 Fprint GoDoc 明确说明：(1) 启用颜色时 n 计入前缀 `c.format()` 与复位 `"\x1b[0m"` 的每个实际交付字节；(2) 禁用颜色（`NoColor` / `NO_COLOR` / `DisableColor()`）时只写正文且 n 仅计正文；(3) 前缀/正文/复位任一写入失败即停止、不写后续片段，n 为截至该错误为止的累计字节且含失败那次局部 n，首个错误返回。措辞与 color.go:281-302 实现一致。

### 5. Fprintf 公开 GoDoc 与实现一致 — 通过
color.go:316-335 的 Fprintf GoDoc 明确说明：启用颜色 n 含前缀与复位；复杂格式与 UTF-8 按真实字节计（UTF-8 多字节字符按字节不按 rune）；禁用颜色仅正文；错误即停 + 累计 n 含失败那次局部 n。措辞与 color.go:336-357 实现一致，复位仍为与 `UnsetWriter` 一致的 `"\x1b[0m"`。

### 6. 兼容示例（Example 函数）可发现、可运行、输出正确 — 通过
color_test.go 新增 4 个带 `// Output:` 的普通 Example 函数，由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行，全部 PASS：
- `ExampleColor_Fprint`：启用颜色 n=14=buf.Len()（5 前缀 + 5 正文 + 4 复位）。
- `ExampleColor_Fprint_disabled`：`DisableColor()` 后 n=5=buf.Len()（仅正文，无 ANSI）。
- `ExampleColor_Fprint_error`：第 1 次 Write 部分写 2 字节并携带 sentinel 错误 → n=2、err=sentinel、writes=1（正文与复位未写）。
- `ExampleColor_Fprintf`：复杂格式 n=17、UTF-8「你好」按字节 n=15，均按真实字节计。

### 7. 示例覆盖兼容性范围、不改变既有调用方式 — 通过
示例展示启用/禁用字节计数、错误即停与累计 n 语义，与 io.Writer 约定兼容，未改变 Fprint/Fprintf 既有调用签名与成功路径输出内容。

### 8. 未跳过旧用例、不放宽断言、无真实外部服务 — 通过
color_test.go 仅新增（+627 行，0 删除）；无 `t.Skip`/`t.Skipf`、无 `testing.Short()` 门控、无 `//go:build`/`// +build` 构建标签门控；全局 `NoColor` 改动均用 `t.Cleanup`/`defer` 恢复；仅用内存 `bytes.Buffer` 与本地 `failWriter` + 哨兵错误，无真实外部服务。

### 9. 基线 review 快照未变 — 通过
基线 `97212fd6…` 未被覆盖；本轮 review 快照 `4fa352223…` 与实现产物 implementation.json（updated_at 09:13:43Z）记录一致。
