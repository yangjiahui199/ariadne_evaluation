# rule_review 报告（本地 review，attempt 0007，本轮完整 CI）

- 阶段：rule_review（本轮完整 CI 的首个子阶段，对当前候选 `Color.Fprint` / `Color.Fprintf` 累计交付做规则 review）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 source 快照：`90481470af0c52da2fb9fe2ddb6575308957cf97086a28fc1479015a01e1a37c`（color.go, color_windows.go, go.mod, go.sum）
- 当前 test 快照：`d284b779f2295763389f75618bcbd90502a39f5f9f3784addd4d51c3607fd9ec`（color_test.go）
- 当前 review 快照：`a874cfec6e3b1743955341e737bae3d2241adbf07ae08b766c45f5ccdd36ee64`（review 范围）
- 快照生成时间：`2026-12-05T10:25:14Z`（本轮实时 `dev_sim snapshot` 复算，与 recorded source/test/review 三组快照完全一致）
- 本轮结论：**规则 review 通过（未发现实现缺陷，本轮不新增任何功能或改动，仅复核并复用既有实现作为 CI 候选）**。

## 1. 候选状态与差异范围

`git status --porcelain` 仅两处修改：`M color.go`、`M color_test.go`；其余为排除目录（`.ariadne`/`.claude`/`.codex`/`.trae`/`artifacts`）。

`git diff -- go.mod go.sum color_windows.go doc.go README.md` 为空 → `go.mod`/`go.sum`/`color_windows.go`/`doc.go`/`README.md` 均未变化，模块依赖未改。

`color.go` 差异（`git diff -- color.go`）确认改动仅限：
- 新增未导出类型 `countingWriter`（`color.go:248-260`）：包裹 `io.Writer`，`Write` 先累加本次实际写出字节 `cw.n += n` 再透传 `(n, err)`。
- 改写 `(*Color).Fprint`（`color.go:293-313`）与 `(*Color).Fprintf`（`color.go:357-377`）：不再依赖 `SetWriter`/`UnsetWriter`，改为按「前缀 `c.format()` → 正文 `fmt.Fprint`/`fmt.Fprintf` → 复位 `fmt.Sprintf("%s[%dm", escape, Reset)`」顺序经 `countingWriter` 写入；任一阶段 `err != nil` 立即 `return cw.n, err`，全部成功 `return cw.n, nil`。
- 在 `Fprint`/`Fprintf` 导出函数补充公开 GoDoc（三项契约 + 兼容示例 + Windows 提示）。

`color_test.go` 差异确认新增：`TestFprintByteCount`、`TestFprintfByteCount`、`TestFprintWriteError`、`TestFprintfWriteError` 及故障 Writer `failWriter`。

## 2. 字节计数契约核对（REQ-1/REQ-4/REQ-5，AC-1~AC-10，通过）

- 启用颜色（`isNoColorSet()` 为 false）时，实现依序写前缀 `c.format()`、正文、复位 `"\x1b[0m"`（4 字节），返回 `cw.n`，故 `n == len(前缀) + len(正文) + len(复位)`：
  - `New(FgRed).Fprint(w,"hi")` → 前缀 `\x1b[31m`(5) + `hi`(2) + `\x1b[0m`(4) = **11**，输出 `\x1b[31mhi\x1b[0m`。✓ AC-1
  - `New(FgRed, Bold).Fprint(w,"hi")` → 前缀 `\x1b[31;1m`(7) + `hi`(2) + 复位(4) = **13**。✓ AC-2（7 字节前缀，n==13 成立）
  - `New(FgRed).Fprintf(w,"%s","hi")` → **11**；`"%s=%d","hi",42` → **14**；`"%s","你好"` → 5 + 6 + 4 = **15**（按 UTF-8 字节计，非 rune 数 2）。✓ AC-7/8/9
- 禁用颜色（`NO_COLOR` 非空 / 全局 `NoColor=true` / `DisableColor()`）时 `isNoColorSet()` 为 true，前缀与复位不写，`n` 仅正文：`Fprint "hi"` → **2**，`Fprintf "%s","你好"` → **6**，均无 ANSI 字节。✓ AC-3/4/10
- 格式化正文仍由 `fmt.Fprintf` 生成，写入顺序、内容与格式化语义未变（仅统计口径变化）。✓ REQ-5

## 3. 错误传播 / 累计 n / 首错即停核对（REQ-6/REQ-7/REQ-8，AC-11~AC-14，通过）

- `countingWriter.Write` 返回底层 `(n, err)`，先把本次 `n`（含部分写出）累加进 `cw.n`。
- `Fprint`/`Fprintf` 对前缀、正文、复位逐段写入并各自检查：`err != nil` 立即 `return cw.n, err`（首个错误原样传播，不吞掉、不以 nil 代替）；随后片段不再写入（首错即停）。
- 前缀出错 → 不写正文/复位；正文局部写出错 → 不写复位；复位出错后本方法已无更多写入。`n` 均等于截至错误（含该次局部写入）的累计字节数。✓ AC-11~14
- 禁用颜色时仅写正文，正文出错同样立即停止。✓ REQ-8

## 4. 自动化回归测试核对（REQ-9，AC-15~AC-17，通过）

- 4 个新增用例均为标准 `TestXxx`（无 build tag），`color_test.go` 无 `t.Skip/t.Skipf/t.SkipNow`，可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现运行。
- Fprint（`TestFprintByteCount`/`TestFprintWriteError`）与 Fprintf（`TestFprintfByteCount`/`TestFprintfWriteError`）两个入口各有对应回归，覆盖启用/禁用颜色与三阶段写入错误。
- 断言为精确相等校验（`n`、`err==sentinel`、`Write` 调用次数、缓冲内容），未删减、未弱化（AC-16）。
- 仅使用 `bytes.Buffer` 与内存 `failWriter`（可注入部分字节 + sentinel 错误、记录调用次数），无网络/文件系统/外部进程（AC-17）。

## 5. 用户可见说明一致性核对（REQ-10，AC-18~AC-21，通过）

- `color.go` 中 `Fprint`/`Fprintf` 公开 GoDoc 已写明三项契约：带颜色字节计数（启用 n=前缀+正文+复位真实字节、禁用 n=仅正文）、局部写失败（首个错误原样传播、n 含该次局部写入字节）、首错即停（首个错误后不再写后续片段）。
- 兼容示例数值与 AC-1/AC-7 一致（`New(FgRed).Fprint(&buf,"hi")` 启用 n==11、`DisableColor()` 后 n==2，Fprintf 同理），并注明 Windows 下自定义 `io.Writer` 需 `colorable.NewColorable()` 包裹 `*os.File`。
- GoDoc 三项契约与实现语义逐一对应，无矛盾。

## 6. 改动范围与兼容性核对（REQ-2，AC-5，通过）

- 修改文件集合为 `{color.go, color_test.go}`，位于允许集合 `{color.go, color_test.go, doc.go, README.md}` 内。
- `go.mod`/`go.sum` 无变化（`git diff -- go.mod go.sum` 为空），未新增/变更模块依赖。
- 低阶公开方法签名不变：`Fprint(w io.Writer, a ...interface{}) (n int, err error)`、`Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)`、`SetWriter(w io.Writer) *Color`、`UnsetWriter(w io.Writer)`、`Set() *Color`、`Unset()` 均与基线一致。
- `countingWriter` 为未导出类型（小写），不构成公开 API 变化。
- 正文写入顺序、写入内容与格式化语义保持不变；错误语义仅在 REQ-6/7/8 允许范围内调整。

## 7. 边界条件核对（通过）

- 前缀/正文/复位三阶段均可出现部分写（0 字节失败、`k>0` 局部失败），`n` 均正确计入已写出字节，`Write` 调用次数与缓冲内容精确匹配。
- 禁用颜色三种形式（`NO_COLOR` 非空、全局 `NoColor=true`、`DisableColor()`）均只写正文。
- 复杂格式（多动词、宽度/精度）与 UTF-8 多字节按字节计数，非 rune。
- 成功路径 `n == buf.Len()`（测试显式断言），保证返回 n 与底层 Writer 实际收到的字节数一致。

## 补充观察（非阻塞，不构成本轮缺陷）

`plan.json`/`plan.md` 中 AC-2 示例将多属性前缀写作 `"\x1b[1;31m"`，而 `New(FgRed, Bold)` 实际按参数顺序输出 `"\x1b[31;1m"`（`color_test.go` 断言与实际一致，且两者同为 7 字节、n==13 均成立）。此为计划文档的措辞顺序笔误，不影响字节计数与输出内容正确性，且 `plan.json`/`plan.md` 不在本轮允许修改文件集合内，本轮不改动。

## 结论

rule_review **通过**：当前候选的 `Color.Fprint`/`Color.Fprintf` 改动在字节计数、错误传播、累计 n、首错即停、边界条件、自动化回归与公开 GoDoc 说明上相互一致，改动仅限 color.go 写入方法与 color_test.go，未改 go.mod/go.sum 与低阶公开方法签名。未发现实现缺陷，本轮不新增任何功能或改动。
