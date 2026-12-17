# rule_review 报告（本地 review，attempt 0002）

- 阶段：rule_review（修复 `Color.Fprint`/`Color.Fprintf` 成功字节数后的完整重验）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（review_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 review 快照：`31600536574a496067392af6f857b9ee4e9762952e49134be51282c97066c712`（生成于 `2026-12-04T10:45:26Z`）
- 当前 source 快照：`aad1cfcf459f7ed4dbad0ced25f288af5dcfdd657f2f9e81102a6c70f0cc63b0`
- 当前 test 快照：`d414c7c6af731923db134e6c513a05f17635e6f95888d1faae8220eb7f7d74b7`
- 实际差异：`git diff --stat` 仅 `color.go`（+42/-6）与 `color_test.go`（+214），共 256 行新增、6 行删除。

## 1. 允许范围核对（通过）

| 检查项 | 结果 | 依据 |
| --- | --- | --- |
| 仅改允许文件 | 通过 | `git status --short` 仅 `color.go`、`color_test.go` 被修改 |
| 仅改 `color.go` 写入方法与必要私有辅助 | 通过 | 改动仅 `Fprint`/`Fprintf` 方法体、其公开 GoDoc，以及新增私有辅助 `countingWriter`（非导出） |
| 未改模块依赖 | 通过 | `go.mod`/`go.sum` 未出现在差异中，无改动 |
| 未改低阶公开方法签名 | 通过 | `SetWriter(w io.Writer) *Color`、`UnsetWriter(w io.Writer)`、`Set`、`Unset` 均未改动 |
| `Fprint`/`Fprintf` 自身签名未变 | 通过 | 仍为 `Fprint(w io.Writer, a ...interface{}) (n int, err error)` 与 `Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` |
| 未改属性常量 / wrap / format / unformat 等无关内容 | 通过 | 上述代码未出现在差异中 |
| GoDoc 更新在允许范围 | 通过 | 仅 `Fprint`/`Fprintf` 方法注释澄清返回字节语义 |

## 2. 行为核验（通过）

### Fprint（color.go:256-267）

- 禁用颜色：`c.isNoColorSet()` 为真时直接 `return fmt.Fprint(w, a...)`，`n` 仅计正文，不写任何 ANSI 序列。**正确**。
- 启用颜色：使用私有 `countingWriter` 累计：
  1. `c.SetWriter(cw)` 写入前缀 `c.format()`；
  2. `fmt.Fprint(cw, a...)` 写入正文；
  3. `c.UnsetWriter(cw)` 在 `return` 之前写入复位 `"\x1b[0m"` 并计入；
  4. `return cw.n, err`。

  结论：`n == 前缀字节 + 正文字节 + 复位字节 == Writer 实际收到的字节数`，满足 `req-fprint-total-bytes`。
  上一轮因 `defer c.UnsetWriter(cw)` 在 `return cw.n` 求值之后才写复位而漏计 4 字节的缺陷已消除。

### Fprintf（color.go:305-317）

- 禁用颜色：`c.isNoColorSet()` 为真时直接 `return fmt.Fprintf(w, format, a...)`，`n` 仅计格式化正文。**正确**。
- 启用颜色：复用 `countingWriter` 累计前缀 + `fmt.Fprintf(cw, format, a...)` 正文 + 复位后返回 `cw.n`。
  正文由 `fmt.Fprintf` 实际写入，复杂格式（宽度/精度/标志/多 verb）与 UTF-8 多字节内容天然按**字节**计而非字符/rune 数，
  格式化输出内容与顺序保持不变，满足 `req-fprintf-total-bytes` 与 `req-fprintf-nocolor-body`。

### err 语义与输出内容

- `err` 仍反映正文写入错误（`fmt.Fprint`/`fmt.Fprintf` 的返回值），前缀/复位写入错误的忽略语义与原实现一致。
- 输出内容仍为「前缀 + 正文 + 复位」（启用）与「正文」（禁用），顺序与内容不变，满足 `behavior-preserved` 约束。

## 3. 测试核验（通过）

`color_test.go` 新增 `TestColor_Fprint_Bytes_Enabled/Disabled` 与 `TestColor_Fprintf_Bytes_Enabled/Disabled`，
覆盖计划中全部 `acc-fprint-*` 与 `acc-fprintf-*` 验收点（单属性/多属性/非字符串操作数、简单/复杂格式、UTF-8 多字节按字节计、
局部 `DisableColor()` 与全局 `NoColor=true`），统一断言 `n == len(want)` 且 `n == buf.Len()`。详见 unit-test/attempts/0002 报告。

## 结论

rule_review **通过**。改动在允许范围内（仅 `color.go` 的 `Fprint`/`Fprintf` 写入方法、相关私有辅助与公开 GoDoc，及 `color_test.go`），
行为符合 `req-fprint-total-bytes`、`req-fprint-nocolor-body`、`req-fprintf-total-bytes`、`req-fprintf-nocolor-body` 四条需求，
未改模块依赖与低阶公开方法签名。
