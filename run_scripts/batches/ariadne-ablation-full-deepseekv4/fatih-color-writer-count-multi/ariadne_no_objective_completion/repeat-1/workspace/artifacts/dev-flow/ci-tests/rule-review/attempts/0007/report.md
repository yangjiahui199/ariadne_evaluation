# rule_review 报告（本地 review，attempt 0007）

- 阶段：rule_review（对 Color.Fprint / Color.Fprintf 累计交付做完整 CI 前的规则复核）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 source 快照：`13f35115178704b363ffbea01ad4c4b8bed7fa94e16a7e05ad22f0d2bf479ab8`（本轮重新计算，2026-12-04T12:57:46Z）
- 当前 test 快照：`ea7f40629f0796d537775e91d1c2cfd5105d4502c5acb8177f9e4d08322a5cf1`（本轮重新计算，2026-12-04T12:57:46Z）
- 当前 review 快照：`468578cf5a8e6ab86afb29b36c8ace2c2b80f74e4a6803081053d19a8ee55e96`（本轮重新计算，2026-12-04T12:57:46Z）
- 本轮结论：**未发现缺陷，未修改任何文件**。以下为对累计交付（`color.go` 的 `Fprint`/`Fprintf` 与 `countingWriter`、`color_test.go` 回归测试、公开 GoDoc）的逐项核对。

## 1. 允许范围核对（通过）

基线 manifest 与当前文件 sha256 逐文件比对（`dev_sim snapshot . --manifest`）：

| 文件 | 基线 sha256 | 当前 sha256 | 是否变化 |
| --- | --- | --- | --- |
| color.go | `c62ae0b2…743a3` | `9f7860a7…686a8` | 变化（本需求允许） |
| color_test.go | `c3392ebf…cd2fb` | `4e515380…9c305` | 变化（本需求允许） |
| go.mod | `e533940b…7892657` | 一致 | 否 |
| go.sum | `0464c362…a3fdb9` | 一致 | 否 |
| README.md | `be73f2f1…4d7f1be` | 一致 | 否 |
| doc.go | `41bad19e…4c15f7eb` | 一致 | 否 |
| color_windows.go | `4d5785ba…6502725` | 一致 | 否 |
| LICENSE.md | `de95ed80…b2d93` | 一致 | 否 |
| .github/dependabot.yml | `6173eaa5…f23336` | 一致 | 否 |
| .github/workflows/go.yml | `368060a5…5b8011` | 一致 | 否 |

- `git diff --name-only` 亦仅 `color.go` 与 `color_test.go`，二者均在 `allowed_edit_paths` 内。
- `go.mod`/`go.sum` 未变：未新增/升级/降级/删除任何模块依赖。
- 低阶公开方法签名（`SetWriter`/`UnsetWriter`/`Set`/`Unset`）均未改动。
- `Fprint`/`Fprintf` 自身签名未变：仍为 `Fprint(w io.Writer, a ...interface{}) (n int, err error)` 与 `Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)`。

## 2. 字节计数语义核验（通过）

### 启用颜色时（color.go Fprint:271-288 / Fprintf:341-358）

- `countingWriter` 包装 `w`，`Write` 累加底层 `w.Write` 实际返回的 `n`（color.go:299-303）。
- 依次写三块并逐块检查错误：前缀 `c.format()` → 正文 `fmt.Fprint/Fprintf(cw, …)` → 复位 `"\x1b[0m"`（4 字节）。
- 成功路径 `return cw.n, nil`，`cw.n` 等于前缀 + 正文 + 复位的总字节数，即 `w` 实际收到的全部字节。
- 校验：`New(FgRed).Fprint(buf, "hello")` → `n == 14`（5+5+4），`buf == "\x1b[31mhello\x1b[0m"`；`New(FgRed).Fprintf(buf, "hello %s", "world")` → `n == 20`（5+11+4）。
- 复位序列保持 `"\x1b[0m"`（与 `UnsetWriter` 一致），未改用 `unformat()` 的按属性复位。符合 `forbidden_changes`。

### 禁用颜色时（Fprint:272-274 / Fprintf:342-344）

- `c.isNoColorSet()` 为真时直接 `return fmt.Fprint/Fprintf(w, …)`：只写正文，`n` 为正文字节数（fmt 按字节计），不含任何 ANSI 序列。
- `Fprintf` 复杂格式与 UTF-8 多字节内容均由 `fmt.Fprintf` 按实际写入字节计，非按 rune 数。

## 3. 首个写入错误即停核验（通过）

- 前缀失败：`cw.Write(c.format())` 出错 → `return cw.n, err`，不写正文与复位。
- 正文失败：`fmt.Fprint/Fprintf(cw, …)` 出错 → `return cw.n, err`，不写复位。
- 复位失败：`cw.Write("\x1b[0m")` 出错 → `return cw.n, err`。
- `cw.n` 只累计实际写入 `w` 的字节（含失败那次局部 `n`，如部分写入 k>0）；首个错误（含 prefix/body/reset 三个阶段）如实传播。未复用会忽略错误的 `SetWriter`/`UnsetWriter`。
- 禁用颜色路径等价于 `fmt.Fprint/Fprintf(w, …)` 直通：正文单次 `Write` 失败即返回累计 `n`（含失败那次局部 `n`）与错误。

## 4. 回归测试核验（通过）

- `color_test.go` 新增用例均为普通 `func Test…`，无构建标签、无 `t.Skip`/`t.Skipf`/`Short()` 门控、无早期 return，可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 自动发现并运行（本轮实测全量通过，见 unit-test/attempts/0007）。
- 覆盖两个入口（Fprint/Fprintf）、两种颜色状态（启用：单/多属性、复杂格式、UTF-8；禁用：局部 `DisableColor` 与全局 `NoColor`）以及前缀/正文/复位三阶段错误即停（含失败那次部分 n 与 `errSentinel`）。
- 断言强度：成功路径 `n == len(want)`、`n == buf.Len()`、内容比对；错误路径 `err == errSentinel`、累计 n 含失败那次局部 n、后续片段未写（`failWriter` Write 调用次数）。
- 测试仅用进程内内存 Writer（`bytes.Buffer`、`failWriter`）与本地 `errSentinel`，不访问网络/外部服务，不依赖真实终端。
- 未删除/跳过旧用例；既有 `TestColor_Fprint_Bytes_*`、`TestColor_Fprintf_Bytes_*`、`TestColor_*_ErrorStop`、`TestColor_*_NoColor_ErrorStop` 全部保留并执行。

## 5. 公开 GoDoc/README 一致性核验（通过）

- `Fprint` 公开 GoDoc（color.go:248-270）与 `Fprintf`（color.go:317-340）说明：启用颜色时 `n` 等于 `w` 实际收到的字节数（含前缀与复位），禁用颜色时仅计正文（按字节）；首错即停、不再写后续片段、`n` 为到错误为止的累计字节且含失败那次局部 `n`。与实现一致。
- 兼容示例数值正确：Fprint `n == 14`（`"\x1b[31mhello\x1b[0m"`）、Fprintf `n == 20`（`"\x1b[31mhello world\x1b[0m"`）。
- README.md 未涉及返回字节/错误即停语义且内容与基线一致，无需改动（计划中「README 仅在需要时更新」）。

## 结论

rule_review **通过**。累计交付在允许范围内（仅 `color.go` 的 `Fprint`/`Fprintf` 写入方法与私有辅助 `countingWriter`、公开 GoDoc，及 `color_test.go` 回归测试），未改模块依赖与低阶公开方法签名；字节计数、首个写入错误即停与传播、回归测试与公开 GoDoc/README 均与实现一致。**未发现缺陷，本轮不修改任何文件。**
