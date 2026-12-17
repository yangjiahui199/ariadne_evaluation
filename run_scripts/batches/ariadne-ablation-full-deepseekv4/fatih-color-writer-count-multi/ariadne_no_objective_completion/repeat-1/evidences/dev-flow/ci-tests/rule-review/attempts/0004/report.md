# rule_review 报告（本地 review，attempt 0004）

- 阶段：rule_review（对 Color.Fprint / Color.Fprintf 自动化回归测试的完整重验）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（review_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 review 快照：`0cf141f671c1bd69e5f844024206a7701f4b6b367e872765122ad7dbe1a7cb5a`（生成于 `2026-12-04T11:37:53Z`）
- 当前 source 快照：`78fe92b8d2405b433a372f8934f812e2ba49e75cbeab41f81f5e3170c2736253`
- 当前 test 快照：`ea7f40629f0796d537775e91d1c2cfd5105d4502c5acb8177f9e4d08322a5cf1`
- 实际差异：`git diff --stat` 仅 `color.go`（+67/-6）与 `color_test.go`（+482），共 543 行新增、6 行删除。

## 1. 允许范围核对（通过）

基线 manifest 逐文件比对：仅 `color.go`（`c62ae0b2…`→当前）与 `color_test.go`（`c3392ebf…`→当前）发生变化；`go.mod`/`go.sum`/`doc.go`/`README.md`/`color_windows.go`/`.github/*` 均未出现在差异中，哈希与基线一致。

| 检查项 | 结果 | 依据 |
| --- | --- | --- |
| 仅改允许文件 | 通过 | 仅 `color.go`、`color_test.go`，均在 `allowed_edit_paths` 内 |
| 仅改 `color.go` 写入方法与必要私有辅助 | 通过 | 改动仅 `Fprint`/`Fprintf` 方法体、其公开 GoDoc，以及新增私有辅助 `countingWriter` |
| 未改模块依赖 | 通过 | `go.mod`/`go.sum` 不在差异中 |
| 未改低阶公开方法签名 | 通过 | `SetWriter`/`UnsetWriter`/`Set`/`Unset` 均未改动 |
| `Fprint`/`Fprintf` 自身签名未变 | 通过 | 仍为 `Fprint(w io.Writer, a ...interface{}) (n int, err error)` 与 `Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` |
| 复位序列内容保持 `"\x1b[0m"` | 通过 | 新实现 `cw.Write([]byte("\x1b[0m"))` 与 `UnsetWriter` 的 4 字节复位一致，未改用 `unformat()` |

## 2. 行为核验（通过）

### Fprint（color.go:260-278）

- 禁用颜色：`c.isNoColorSet()` 为真时直接 `return fmt.Fprint(w, a...)`，直通正文，`n` 仅计正文，正文首个写入错误即停并如实传播。符合 `req-fprint-nocolor-body`、`req-fprint-nocolor-stop-on-error`。
- 启用颜色：使用私有 `countingWriter`，依次写前缀（`c.format()`）→ 正文（`fmt.Fprint(cw, a...)`）→ 复位（`"\x1b[0m"`），逐块检查 error，任一步失败立即 `return cw.n, err`，不再写后续片段；`cw.n` 只累计实际写入 `w` 的字节（含失败那次局部 `n`）；成功时 `n == 前缀 + 正文 + 复位`。符合 `req-fprint-total-bytes`、`req-fprint-stop-on-error`。

### Fprintf（color.go:318-336）

- 禁用颜色：直接 `return fmt.Fprintf(w, format, a...)`，直通格式化正文。符合 `req-fprintf-nocolor-body`、`req-fprintf-nocolor-stop-on-error`。
- 启用颜色：复用同一 `countingWriter`，依次写前缀 → 格式化正文（`fmt.Fprintf(cw, ...)`，按实际写入字节计，UTF-8 多字节按字节而非字符）→ 复位，逐块检查 error、首错即停并传播、`cw.n` 含失败那次局部 n。符合 `req-fprintf-total-bytes`、`req-fprintf-stop-on-error`。

### countingWriter（color.go:283-292）

- `Write` 只做 `cw.n += n` 并原样透传 `err`，不吞错误、不放大 n；未实现 `io.StringWriter`，故 `fmt.Fprint/Fprintf` 全部经 `Write` 计数，无绕过计数路径。

## 3. 回归测试核验（通过）

`color_test.go` 新增用例覆盖计划 `acc-regression-*` 与 `acc-fprint-*`/`acc-fprintf-*`：

- 两入口：`Fprint`（`TestColor_Fprint_Bytes_*`、`TestColor_Fprint_ErrorStop`、`TestColor_Fprint_NoColor_ErrorStop`）与 `Fprintf`（`TestColor_Fprintf_Bytes_*`、`TestColor_Fprintf_ErrorStop`、`TestColor_Fprintf_NoColor_ErrorStop`）。
- 两状态：启用颜色（单/多属性、非字符串操作数、复杂格式 `%-8s=%04d`、UTF-8 `"héllo"` 6 字节/5 字符）与禁用颜色（局部 `DisableColor()`、全局 `NoColor=true`）。
- 三阶段错误即停：`failWriter` 按 1-based `failAt` 注入失败（1=前缀、2=正文、3=复位）并统计 Write 次数；覆盖前缀失败（n==0）、正文失败（n==5）、复位失败（n==10）、前缀部分写入 k=2（n==2），断言 `err == errSentinel`、`n` 含失败那次局部写入字节、后续片段未写。
- 禁用颜色错误即停：正文部分写入 k=2 时 `n==2`、`err == errSentinel`、无前缀/复位。

测试质量约束核验：

- 可发现性：均为普通 `func Test...` 函数，无构建标签、无 `t.Skip`/`t.Skipf`，可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行。
- 不跳过旧用例：既有 `TestColor`、`TestColorEquals`、`TestNoColor`、`TestNoColor_Env`、`Test_noColorIsSet`、`TestColorVisual`、`TestNoFormat`、`TestNoFormatString`、`TestColor_Println_Newline`、`TestColor_Sprintln_Newline`、`TestColor_Fprintln_Newline`、`TestIssue206_1`、`TestIssue206_2`、`TestIssue218`、`TestRGB` 全部保留。
- 不放松断言：成功路径保留 `n==len(want)`、`n==buf.Len()`、内容比对；错误路径保留 sentinel 相等、累计 n 含部分 n、Write 调用次数比对。
- 不使用真实外部服务：仅用进程内内存 `bytes.Buffer` 与 `failWriter` 及本地 `errSentinel`，不访问网络、不依赖真实终端。

## 结论

rule_review **通过**。改动在允许范围内（仅 `color.go` 的 `Fprint`/`Fprintf` 写入方法、私有辅助 `countingWriter` 与公开 GoDoc，及 `color_test.go`），行为符合需求，未改模块依赖与低阶公开方法签名，回归测试满足可发现性、不跳过旧用例、不放松断言、不使用真实外部服务的约束。
