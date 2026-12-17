# 需求与执行计划：修复 color.go 写入方法的字节计数与写入错误语义，并补充 Fprint/Fprintf 自动化回归测试与公开文档说明

- 计划 ID：`fatih-color-writer-count`
- 业务根目录：`.`（模块 `github.com/fatih/color`）
- 更新时间：2026-12-05T13:10:20Z
- 计划动作：`updated`（新增 Color.Fprint / Color.Fprintf 公开文档说明需求与验收，范围限定为仅文档/注释变更，并新增文档 TODO 与验证 TODO）

## 背景与问题

`color.go` 中两组写入方法（共四个函数）以「先写彩色前缀、再写正文、最后写复位」的方式向目标写出三段字节：

- 面向显式 `io.Writer` 的一组：`Fprint(w, a...)`、`Fprintf(w, format, a...)`
- 面向全局 `Output` 的一组：`Print(a...)`、`Printf(format, a...)`

任务所称「两种写入方法」即指这两组共四个方法；`Fprintln`/`Println` 通过 `c.wrap(...)` 一次写出整串（前缀+正文+复位+换行），不涉及多段写入，不在本修复范围。

现有实现存在两个问题：

1. **字节计数**：只返回正文 `fmt.Fprint/Fprintf` 的 `n`，未计入前缀 `c.format()` 与复位 `resetSeq()`（`"\x1b[0m"`）。
2. **错误语义**：`SetWriter`/`Set` 写前缀、`UnsetWriter`/`unset` 写复位的错误被丢弃；复位经 `defer` 无条件执行——即便正文写入失败仍会写出复位；`n` 用 `len(c.format())+len(resetSeq())` 静态估计，未反映真实累计写出字节数。

本计划要求同时修正这两点：成功路径字节流保持不变，仅 `n` 与错误路径行为变化；同时保留低阶接口兼容（不修改 `SetWriter`/`UnsetWriter`/`Set`/`Unset` 签名及直接调用行为）。

在此基础上，本计划新增针对 `Fprint` 与 `Fprintf` 两个打印入口的自动化回归测试：覆盖两入口、颜色启用与关闭两场景、每阶段写入失败错误路径，并要求回归可被固定命令发现并运行、完成后保存命令/退出码/测试结果。

## 有效需求

- **R1**：`Fprint`、`Print`、`Fprintf`、`Printf` 返回的 `n` 等于实际写出字节数：成功时 `n` = 前缀+正文+复位总字节数；任一片段部分写入失败时 `n` = 失败片段之前各片段已写出字节数与失败片段自身实际写出字节数（其返回的 `n`）之和，不使用静态长度估计。
- **R2**：成功路径（无写入错误）写出的字节序列与修复前逐字节一致；颜色禁用（NoColor/DisableColor/NO_COLOR）时的输出与 `n` 语义不变；`SetWriter`/`UnsetWriter`/`Set`/`Unset` 低阶公开方法签名及其直接调用行为不变；`go.mod`/`go.sum` 与模块依赖不变；`Fprintln`/`Println` 等未受影响方法不变。
- **R3**：前缀、正文、复位任一片段写入失败时，传播该片段产生的第一个错误，并在失败后不再写入任何后续片段（前缀失败不写正文与复位；正文失败不写复位）。
- **R4**：为 `Fprint` 与 `Fprintf` 两个入口补充自动化回归测试：两入口各自在颜色启用/关闭两场景下写出字节流与 `n` 正确；颜色启用时前缀/正文/复位每阶段写入失败的错误路径（首个错误、累计 `n`、停止写入）；回归不跳过旧用例、不放松断言、不使用真实外部服务。
- **R5**：新增回归可被固定命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行；完成后对实际变更做本地 review，并保存命令文本、退出码与测试结果。
- **R6**：为 `Color.Fprint` 与 `Color.Fprintf` 补充公开文档说明（仅文档/注释，不新增功能或代码逻辑），覆盖三点：1) 新行为说明、边界说明与兼容例子（颜色启用三段写出、颜色禁用仅正文；注释内嵌兼容代码示例；Windows 上 `*os.File` 需 `colorable.NewColorable()` 包装）；2) 开启颜色时的实际字节数契约（`n` = `len(c.format())` + 正文实际写出字节数 + `len(resetSeq())`，含 `New(FgRed).Fprint(w, "foo")` → `"\x1b[31mfoo\x1b[0m"`、`n`=12 的例子）；3) 局部写失败场景与停止契约（前缀/正文/复位任一片段失败返回首个错误、`n`=出错前累计写出字节数、失败后不再写后续片段；颜色禁用仅正文阶段）。

## 验收标准

- **A1**（R1）：颜色启用且无写入错误时，`n` = 前缀+正文+复位总字节数。例：`New(FgRed).Fprint(w, "foo")` 的 `n` 为 12，写出 `"\x1b[31mfoo\x1b[0m"`。
- **A2**（R1）：多参数/格式化成功场景同样计入前缀与复位。
- **A3**（R2）：颜色禁用（NoColor/DisableColor/NO_COLOR）时 `n` = 正文字节数，写出不含转义，不产生前缀/复位写入。
- **A4**（R2）：成功路径字节流逐字节一致，仅 `n` 与错误路径行为变化。
- **A5**（R2）：低阶公开方法签名与直接调用行为不变、`go.mod`/`go.sum` 未改、`Fprintln`/`Println` 保持现状。
- **A6**（R1）：新增/扩展测试通过，既有测试全部通过，固定命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0。
- **A7**（R3）：前缀写入失败 → 返回该错误、`n`=前缀片段实际写出字节数、不写正文与复位。
- **A8**（R3）：正文写入失败 → 返回该错误、`n`=前缀+正文片段实际写出字节数、不写复位。
- **A9**（R3）：复位写入失败 → 返回该错误、`n`=前缀+正文+复位片段实际写出字节数。
- **A10**（R1）：累计 `n` 语义：任一片段部分写入时 `n` 为各片段返回 `n` 的累加（含失败片段自身 `n`）。
- **A11**（R4）：颜色启用 Fprint 回归：`New(FgRed).Fprint(w, "foo")` 写出 `"\x1b[31mfoo\x1b[0m"` 且 `n`=12；多参数场景同样计入前缀/复位。
- **A12**（R4）：颜色启用 Fprintf 回归：`New(FgRed).Fprintf(w, "%s-%d", "x", 2)` 写出 `"\x1b[31mx-2\x1b[0m"` 且 `n`=len(前缀+正文+复位)。
- **A13**（R4）：颜色关闭 Fprint/Fprintf 回归：NoColor/DisableColor/NO_COLOR 三种方式下写出仅为正文、`n`=正文字节数、无转义、不写前缀/复位。
- **A14**（R4）：每阶段写入失败错误路径回归：Fprint 与 Fprintf 的前缀/正文/复位任一阶段失败时返回该阶段首个错误、`n`=累计实际字节（含失败片段自身 `n`）、失败后不再写后续片段；颜色关闭仅正文阶段。
- **A15**（R4）：回归不跳过既有用例、不放松既有断言、不使用真实外部服务（仅内存 bytes.Buffer 与自定义失败 writer）。
- **A16**（R5）：固定命令实际发现并运行新增回归且退出码 0；完成后本地 review 实际变更，并保存命令文本、退出码与测试结果。
- **A17**（R6）：color.go 的 Fprint/Fprintf 公开 GoDoc 及/或 README.md 说明新行为与边界（颜色启用三段写出、颜色禁用仅正文无转义），含注释内嵌兼容代码示例，并保留/补充 Windows 上 `*os.File` 需 `colorable.NewColorable()` 包装的说明。
- **A18**（R6）：文档明确颜色启用时 `n` = `len(c.format())` + 正文实际写出字节数 + `len(resetSeq())`，并给出 `New(FgRed).Fprint(w, "foo")` → `"\x1b[31mfoo\x1b[0m"`、`n`=12 的具体例子。
- **A19**（R6）：文档明确前缀/正文/复位任一片段写入失败时返回首个错误、`n`=出错前累计写出字节数（含失败片段自身 `n`）、失败后不再写后续片段；颜色禁用仅正文阶段。
- **A20**（R6）：变更严格限定为仅文档/注释（color.go 仅 Fprint/Fprintf GoDoc、README.md 仅文档说明，不碰函数签名/实现体/测试代码/依赖）；验证为本地 review + 固定命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 且保存命令/退出码/结果；不安排模拟编译、部署、功能测试、AB 或 CD。

## 实现 TODO

- **T1**（implement，R1/R2/R3，A1-A4/A7-A10）：在 `color.go` 四种方法中改为逐片段顺序写入并对每片段检查错误、累计 `n`，失败后立即返回且不写后续片段。
- **T2**（implement，R1/R2/R3/R4，A1-A4/A6-A15）：在 `color_test.go` 补充 Fprint/Fprintf 回归测试与错误语义/累计 `n` 测试（覆盖点见下）。
- **T3**（implement，R1/R3，A5）：如需要则澄清公开 GoDoc/README 的 `n` 与错误语义（可选，文档已准确可不动）。
- **T4**（ci，R1/R2/R3/R5，A5-A10/A16，依赖 T1/T2/T3）：仅本地 review + 单元测试（固定命令），保存命令/退出码/测试结果，不执行模拟编译、部署、功能测试、AB 或 CD。
- **T5**（implement，R6，A17-A20）：仅更新 color.go 中 Fprint/Fprintf 公开 GoDoc 注释及/或 README.md，覆盖新行为/边界/兼容例子、颜色启用字节数契约、局部写失败与停止契约；示例为注释内嵌代码块（不新增可运行 Example 测试函数），不改动函数签名/实现体/测试代码/依赖。
- **T6**（ci，R6，A20，依赖 T5）：仅本地 review（核对 diff 仅文档/注释、无代码/测试/依赖变化）+ 单元测试（固定命令），保存命令文本、退出码与测试结果；不执行模拟编译、部署、功能测试、AB 或 CD。

### T2 需覆盖的 `_test.go` 覆盖点

- **颜色启用成功路径**：Fprint/Fprintf 写出前缀+正文+复位、`n`=总字节数（多参数/格式化一并覆盖）。
- **颜色关闭路径**：NoColor=true、DisableColor()、NO_COLOR 环境变量非空三种方式下，Fprint/Fprintf 写出仅为正文、`n`=正文字节数、无转义。
- **每阶段首个错误传播**：对 Fprint 与 Fprintf 分别断言前缀、正文、复位任一阶段失败 → 返回该阶段首个错误、`n`=累计实际字节（含失败片段自身 `n`）、失败后不再写后续片段。
- **回归约束**：不跳过既有用例、不放松既有断言、不使用真实外部服务；既有字节计数测试保持通过。

## 约束

- 允许修改：`color.go`（仅写入方法及必要内部辅助）、`color_test.go`、`doc.go`、`README.md`。
- 禁止修改：`go.mod`、`go.sum`、`color_windows.go`，及任何模块依赖。
- 受保护签名：`SetWriter`、`UnsetWriter`、`Set`、`Unset`（低阶公开方法，签名与直接调用行为均不变）。
- 成功路径字节流逐字节不变；错误路径按 R3 停止写入后续片段（与旧 `defer` 无条件复位行为不同，属本需求要求的修正）。
- 测试命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`。
- 回归约束：不跳过旧用例、不放松断言、不使用真实外部服务（仅内存 bytes.Buffer 与自定义失败 writer）。
- 验证产物：完成后本地 review 实际变更，并保存命令文本、退出码与测试结果。
- 覆盖率：任务未规定阈值，不自行设定。
- 流程边界：本地 review + 单元测试；不执行模拟编译、部署、功能测试、AB 或 CD。
- 本轮文档范围：仅更新文档/注释（color.go 仅 Fprint/Fprintf 公开 GoDoc、README.md 仅文档性说明），不新增任何功能或代码逻辑，不修改 color_test.go、go.mod、go.sum、color_windows.go 及任何测试代码或依赖；文档示例为注释内嵌代码块，不新增可运行 Example 测试函数。
- 用户未要求 AB/CD，不生成相关 TODO。
