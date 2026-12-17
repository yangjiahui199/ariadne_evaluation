# Rule Review 报告（attempts/0006）：累计交付一致性复核

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 基线快照（review baseline）：`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`
- 当前 review 快照：`633df19732993ee2d3390d5e0cd37070ec8fc762c845ac59d3831dc8d94159b2`
- 当前 source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- 当前 test 快照：`bccde8b6ad288306e0db5e0d20d50a9b6339b2c76309e380edc403897832bdad`
- 快照生成时间：2026-12-05T09:51:17Z

## 结论：passed

本轮对当前候选上**已累计完成**的 `Color.Fprint` / `Color.Fprintf` 交付做一次性一致性复核（写入方法改动 + 边界语义 + 自动化回归测试 + 公开说明），逐项核对四者是否相互一致。当前工作区内容与本轮 source/test/review 快照完全一致（与上一轮 attempts/0005 记录相同，无增量代码改动）。未发现缺陷，未做任何代码改动。

## 累计变更清单（相对基线）

- `color.go`：新增未导出辅助 `writeString`；重写 `Color.Fprint` 与 `Color.Fprintf` 方法体；为两者补充公开 GoDoc。
- `color_test.go`：新增 `TestColor_Fprint_ByteCount`、`TestColor_Fprintf_ByteCount`、`TestColor_Fprint_StopsOnWriteError`、`TestColor_Fprintf_StopsOnWriteError`，并新增 `failWriter` 测试替身。
- `README.md`、`doc.go`、`color_windows.go`、`go.mod`、`go.sum` 均与基线一致（未改动）。

## 逐项一致性核对

### 1. 写入方法改动 vs 计划语义

- **启用颜色（`c.isNoColorSet()` 为假）**：`Fprint` 依次 `writeString(w, c.format())` → `writeString(w, fmt.Sprint(a...))` → `writeString(w, fmt.Sprintf("%s[%dm", escape, Reset))`，`n` 累加三段真实写入字节（`n += nn`），包含 ANSI 前缀 `\x1b[<params>m` 与通用复位 `\x1b[0m` 字节。与 `req-fprint-n` / `acc-enabled` 一致；复位序列保持 `SetWriter`/`UnsetWriter` 的通用 `\x1b[0m`，未改用 `wrap()`/`unformat()`，不改变既有输出字节序列。
- **`Fprintf`** 与 `Fprint` 对称：前缀 `c.format()` + 正文 `fmt.Sprintf(format, a...)` + 复位 `\x1b[0m`，按字节累加，格式化正文由 `fmt.Sprintf` 原样生成，复杂格式与多字节 UTF-8 按字节计、不按 rune 数、内容完整保留。与 `req-fprintf-n` / `acc-fprintf-enabled` / `acc-fprintf-utf8` 一致。
- **禁用颜色（`c.isNoColorSet()` 为真）**：直接 `return fmt.Fprint(w, a...)` / `return fmt.Fprintf(w, format, a...)`，`n` 只等于正文字节、不含 ANSI。与 `acc-disabled` / `acc-fprintf-disabled` 一致。

### 2. 首错即停语义

- `writeString`：`io.WriteString` 返回 `(n, err)`；`err != nil` 时返回 `(n, err)`（保留部分字节与真实错误）；`err == nil` 且 `n != len(s)` 时返回 `(n, io.ErrShortWrite)`；否则 `(n, nil)`。
- `Fprint`/`Fprintf` 每个片段写入后立即检查 `err`，`err != nil` 即 `return n, err`，不再写后续片段；无错误时写完全部三段后 `return n, err`（此时 `err` 为 nil 或最后一段复位错误）。
- 错误可发生在前缀/正文/复位任意一处，与 `req-err-stop` / `acc-err-prefix` / `acc-err-body` / `acc-err-reset` / `acc-err-none` 一致；含短写（`io.ErrShortWrite`）与「部分字节 + 错误」两种情形。

### 3. 自动化回归测试 vs 计划验收

- 两个打印入口：`TestColor_Fprint_*` 与 `TestColor_Fprintf_*` 对称覆盖（`acc-reg-entrypoints`）。
- 启用/关闭颜色：`ByteCount` 各含 `enabled`（`EnableColor()`）/`disabled`（`DisableColor()`），显式固定颜色状态、不受环境变量影响（`acc-reg-states`）。
- 各阶段首错即停：`StopsOnWriteError` 各含前缀/正文/复位 × {error、short_write、partial_write_with_error} 共 9 个子用例，断言 `n`、`err`、缓冲区内容与 `w.calls == failOn`（出错后不再写后续片段）（`acc-reg-stage-errors`、`acc-reg-assert-prior`）。
- 可发现/不跳过/不放松/无外部服务：普通 `go test` 函数；全文件无 `t.Skip`、无 `//go:build` 排除；`git diff` 仅有新增行、未删除或放宽既有断言；仅用内存 `bytes.Buffer` 与本地 `failWriter`（`acc-reg-discoverable`）。

### 4. 公开说明 vs 实现语义

`color.go` 中 `Fprint`/`Fprintf` 的公开 GoDoc 覆盖：

- 启用颜色时 `n` 为三段真实字节累计、含 ANSI 前缀与复位字节（`acc-doc-enabled`）。
- 禁用颜色时只计正文字节、无 ANSI（`acc-doc-disabled`）。
- 任一局部写入首个错误（含短写）即停止后续片段、返回累计成功 `n` 与首个错误（`acc-doc-errstop`）。
- `Fprintf` 按字节计、复杂格式与 UTF-8 按字节不按字符、`fmt.Sprintf` 保留格式化内容（`acc-doc-fprintf`）。
- 兼容性示例数值与实现一致：`New(FgRed).Fprint(w, "hi")` → `\x1b[31m`(5) + `hi`(2) + `\x1b[0m`(4) = 11；禁用 `n==2`；`Fprintf(w, "%s=%d", "x", 3)` → 5 + 3 + 4 = 12；禁用 `n==3`；UTF-8 `"héllo"` 6 字节（`acc-doc-compat`）。

GoDoc 与实现、测试三方相互一致，无矛盾。README.md 未改（仅含用法示例，无字节计数相关冲突说明），属于「color.go 公开 GoDoc」这一允许载体。

### 5. 范围 / 依赖 / 签名 / 不相关行为

| 核对项 | 结果 |
| --- | --- |
| 变更文件范围 | 仅 `color.go`（`Fprint`/`Fprintf` 写入方法 + 未导出 `writeString` + GoDoc）与 `color_test.go`（回归用例），均在允许路径内；`doc.go`/`README.md`/`color_windows.go` 未改（`acc-scope`） |
| 模块依赖 | review manifest 中 `go.mod` sha256 `e533940b…`、`go.sum` `0464c362…` 与基线一致，未增删 require（`req-no-deps`） |
| 禁止文件 | `color_windows.go` sha256 `4d5785ba…` 与基线一致 |
| 低阶公开方法签名 | `Fprint`/`Fprintf`/`SetWriter`/`UnsetWriter`/`Print`/`Printf`/`Println`/`Fprintln`/`Sprint` 系列签名均未变；`writeString` 为未导出辅助，不改变公开 API |
| 不相关行为 | 除 `Fprint`/`Fprintf` 返回 `n` 与首错即停错误传播外，成功路径输出字节序列不变（前缀 `c.format()`、复位 `\x1b[0m` 均与既有 `SetWriter`/`UnsetWriter` 一致）；`Print`/`Printf`/`Println`/`Fprintln`/`Sprint` 系列未改（`req-behavior` / `acc-review`） |
| 文档只更新相关说明 | GoDoc 仅补充 `Fprint`/`Fprintf` 行为/边界/兼容性示例，未新增其他功能（`acc-doc-scope`） |

## 违规项

无。未发现写入方法、边界语义、回归测试与公开说明之间的不一致，亦未发现越界文件、依赖变更、公开方法签名变更、跳过旧用例、放松断言或真实外部服务。

## 附带观察（非本轮交付缺陷，未做改动）

`TestColor_Fprintln_Newline`（既有用例，非本交付新增/修改）在**单独**以 `-run 'TestColor_Fprint|TestColor_Fprintf'` 隔离运行时，因正则把 `Fprintln` 前缀匹配到 `Fprint` 而误带入该用例，且其依赖 `TestColor` 先设置全局 `NoColor=false` 的顺序副作用（非 tty 下 `NoColor` 初始为 true），隔离运行会得到 `got: "foo\n"`。这是既有测试的顺序耦合问题，与本交付无关、不在允许改动范围内。**要求的完整命令** `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 运行全部用例，`TestColor` 先执行并置 `NoColor=false`，因此该用例与全部用例均通过（退出码 0）。未对此做任何修改。

证据：`diff.txt`（本目录）、`artifacts/dev-flow/worktree/baseline.json`、`artifacts/dev-flow/ci-tests/unit-test/attempts/0006/`（本轮 UT 证据）。
