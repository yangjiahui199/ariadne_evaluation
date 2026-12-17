# rule_review 报告（本地 review，attempt 0003）

- 阶段：rule_review（对「错误即停 + 累计字节」实现变更的完整重验）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（review_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 review 快照：`0cf141f671c1bd69e5f844024206a7701f4b6b367e872765122ad7dbe1a7cb5a`（生成于 `2026-12-04T11:37:53Z`）
- 当前 source 快照：`78fe92b8d2405b433a372f8934f812e2ba49e75cbeab41f81f5e3170c2736253`
- 当前 test 快照：`ea7f40629f0796d537775e91d1c2cfd5105d4502c5acb8177f9e4d08322a5cf1`
- 实际差异：`git diff --stat` 仅 `color.go`（+61/-6）与 `color_test.go`（+482），共 543 行新增、6 行删除。

## 1. 允许范围核对（通过）

review manifest（当前）与 baseline manifest 逐文件比对：仅 `color.go`（`c62ae0b2…`→`b1bbf3df…`）与 `color_test.go`（`c3392ebf…`→`4e515380…`）发生变化，其余文件（`.github/*`、`LICENSE.md`、`README.md`、`color_windows.go`、`doc.go`、`go.mod`、`go.sum`）哈希均与基线一致。

| 检查项 | 结果 | 依据 |
| --- | --- | --- |
| 仅改允许文件 | 通过 | 仅 `color.go`、`color_test.go`，均在 `allowed_edit_paths` 内 |
| 仅改 `color.go` 写入方法与必要私有辅助 | 通过 | 改动仅 `Fprint`/`Fprintf` 方法体、其公开 GoDoc，以及新增私有辅助 `countingWriter`（非导出） |
| 未改模块依赖 | 通过 | `go.mod`/`go.sum` 哈希与基线一致，无改动 |
| 未改低阶公开方法签名 | 通过 | `SetWriter(w io.Writer) *Color`、`UnsetWriter(w io.Writer)`、`Set`、`Unset` 均未改动 |
| `Fprint`/`Fprintf` 自身签名未变 | 通过 | 仍为 `Fprint(w io.Writer, a ...interface{}) (n int, err error)` 与 `Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` |
| 未改属性常量 / wrap / format / unformat 等无关内容 | 通过 | 上述代码哈希未变，未出现在差异中 |
| 复位序列内容保持 `"\x1b[0m"` | 通过 | 新实现 `cw.Write([]byte("\x1b[0m"))` 与 `UnsetWriter` 的 `fmt.Fprintf(w, "%s[%dm", escape, Reset)` 字节一致（4 字节），未改用 `unformat()` |

## 2. 行为核验（通过）

### Fprint（color.go:260-278）

- 禁用颜色：`c.isNoColorSet()` 为真时直接 `return fmt.Fprint(w, a...)`，直通正文，`n` 仅计正文，正文首个写入错误即停并如实传播。**正确**（`req-fprint-nocolor-body`、`req-fprint-nocolor-stop-on-error`）。
- 启用颜色：使用私有 `countingWriter`，依次写三块并逐块检查 error：
  1. `cw.Write([]byte(c.format()))` 写前缀，出错立即 `return cw.n, err`；
  2. `fmt.Fprint(cw, a...)` 写正文，出错立即 `return cw.n, err`；
  3. `cw.Write([]byte("\x1b[0m"))` 写复位，出错立即 `return cw.n, err`；
  4. 全部成功 `return cw.n, nil`。

  结论：任一步写入错误后立即停止、不再写后续片段；`cw.n` 只累计实际写入 `w` 的字节（`countingWriter.Write` 内 `cw.n += n`，包含失败那次局部写入返回的 `n`，如部分写入 k>0）；前缀/正文/复位的第一个错误均如实传播；成功时 `n == 前缀 + 正文 + 复位 == Writer 实际收到的字节数`。满足 `req-fprint-total-bytes` 与 `req-fprint-stop-on-error`。

### Fprintf（color.go:318-336）

- 禁用颜色：直接 `return fmt.Fprintf(w, format, a...)`，直通格式化正文，按正文首个错误停止。**正确**（`req-fprintf-nocolor-body`、`req-fprintf-nocolor-stop-on-error`）。
- 启用颜色：复用同一 `countingWriter`，依次写前缀（`c.format()`）、格式化正文（`fmt.Fprintf(cw, format, a...)`，按实际写入字节计，复杂格式与 UTF-8 多字节内容按字节而非字符/rune 数）、复位（`"\x1b[0m"`），逐块检查 error、首错即停并传播、`cw.n` 含失败那次局部 n。满足 `req-fprintf-total-bytes` 与 `req-fprintf-stop-on-error`。

### countingWriter（color.go:283-292）

- `Write` 只对底层 `w.Write` 的返回值做 `cw.n += n` 并原样透传 `err`，不吞错误、不放大 n；未实现 `io.StringWriter`，故 `fmt.Fprint/Fprintf` 全部经 `Write` 计数，无绕过计数路径。

## 3. 测试核验（通过）

`color_test.go` 新增用例覆盖计划全部 `acc-fprint-*` 与 `acc-fprintf-*`：

- 启用颜色成功：单属性/多属性/非字符串操作数、简单/复杂格式（`%-8s=%04d`）、UTF-8 多字节（`"héllo"` 6 字节/5 字符），统一断言 `n == len(want)` 且 `n == buf.Len()`。
- 禁用颜色成功：局部 `DisableColor()` 与全局 `NoColor=true`，断言 `n` 只计正文且无 ANSI 序列。
- 错误即停：`failWriter` 按 1-based `failAt` 注入失败并统计 Write 次数；覆盖前缀失败、正文失败、复位失败、前缀部分写入（k=2）四种情形，断言 `n == 累计字节（含失败那次局部 n）`、`err == errSentinel`、后续片段未写。
- 禁用颜色错误即停：正文部分写入（k=2）时 `n == 2`、`err == errSentinel`、无前缀/复位。

详见 unit-test/attempts/0003 报告。

## 结论

rule_review **通过**。改动在允许范围内（仅 `color.go` 的 `Fprint`/`Fprintf` 写入方法、私有辅助 `countingWriter` 与公开 GoDoc，及 `color_test.go`），行为符合 8 条需求（`req-fprint-*`、`req-fprintf-*` 的字节计数与首个写入错误即停），未改模块依赖与低阶公开方法签名。
