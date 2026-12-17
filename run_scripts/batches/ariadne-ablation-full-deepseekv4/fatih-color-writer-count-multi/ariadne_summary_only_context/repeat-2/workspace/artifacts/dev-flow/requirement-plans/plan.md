# 需求与执行计划：写入方法按字节计数与错误传播

- plan_id: `requirement-plans/writer-byte-count`
- 更新时间：2026-12-05T10:29:13Z
- 状态：active
- 业务根目录：项目根目录 `.`（`github.com/fatih/color`）

## 概述

color 包的写入方法（`Fprint`、`Print`、`Fprintf`、`Printf`）返回的字节数 `n` 必须按**实际写入到目标 writer 的字节数**计算（启用颜色时包含写入的 ANSI 转义序列），而非按 rune/字符数计算；`Fprintf` 的复杂格式与 UTF-8 内容均按字节计数且输出内容不变。

错误传播要求：任一写入方法依次执行**前缀**（启用颜色的 ANSI 转义序列）、**正文**（格式化内容）、**复位**（重置序列）三处局部写入时，任一局部写入遇到第一个错误即**立即停止后续片段写入**，返回该错误与截至出错点的累计字节数 `n`，且 `n` 包含发生错误那次局部写入实际写入的字节数。两种写入方式（显式 `io.Writer` 的 `Fprint`/`Fprintf`，全局 `Output` 的 `Print`/`Printf`）均传播前缀/正文/复位中出现的第一个错误。

本次新增**自动化回归测试**要求：为 `Color.Fprint` 与 `Color.Fprintf` 补充可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 发现并执行的回归测试，覆盖两个打印入口、颜色启用与关闭两种情形、前缀/正文/复位各阶段写入错误处理；不跳过旧用例、不放松断言、不使用真实外部服务；本轮范围仅限代码 review 与 UT。

本次新增**文档/说明更新**要求：仅更新 `color.go` 公开 GoDoc 或 `README.md`，补充 `Color.Fprint` 与 `Color.Fprintf` 的新行为说明——启用颜色时实际写入字节数（含 ANSI 颜色码）、发生局部写失败时的行为、写失败后不再继续写后续片段的契约、兼容示例；范围严格限定为文档/说明更新、不新增任何功能；本地 review 与指定 UT 命令为后续阶段验收约束；AB/CD 未要求，不生成对应 TODO。

## 需求

- **R1 写入方法按字节计数（非 rune/字符数）**：`Fprint`、`Print`、`Fprintf`、`Printf` 返回的 `n` 是实际写入字节数；启用颜色时 = 内容字节 + ANSI 前缀字节 + 重置序列字节，禁用颜色时 = 内容字节。按 `len(bytes)`，不得按 rune/字符。
- **R2 Fprintf 复杂格式与 UTF-8 内容均按字节计数**：`Fprintf` 按 `fmt.Fprintf` 语义格式化，返回字节数；复杂格式（多动词/宽度/精度/标志）与多字节 UTF-8（rune 数 ≠ 字节数）均按字节计算。
- **R3 格式化输出内容保持不变**：引入/扩展按字节计数后，写入内容不得改变；内容部分与 `fmt.Fprintf`/`fmt.Fprint` 一致，UTF-8 不重编码/截断，仅按既有行为包裹 ANSI 转义序列。
- **R4 前缀/正文/复位任一局部写入遇错即停并返回首个错误**：四个写入方法依次执行前缀/正文/复位三处局部写入，任一局部写入返回错误即停止后续局部写入并把该错误作为返回值返回，错误不得被吞掉或丢弃。
- **R5 累计字节数 n 含发生错误那次局部写入的字节数**：返回 `n` = 已完成片段字节 + 出错那次局部写入返回错误前实际写入的字节；未出错时 `n` 等于全部片段字节之和（保持 R1/R2 语义）。
- **R6 两种写入方式均传播前缀/正文/复位中出现的第一个错误**：显式 `io.Writer` 方式（`Fprint`/`Fprintf`）与全局 `Output` 方式（`Print`/`Printf`）都必须传播前缀/正文/复位中出现的第一个错误并停止后续写入。
- **R7 Fprint/Fprintf 自动化回归可被指定命令发现执行，覆盖双入口、颜色启闭与各阶段写入错误**：`color_test.go` 为 `Color.Fprint` 与 `Color.Fprintf` 提供可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 发现并执行的回归测试；覆盖两个入口（`Fprint`/`Fprintf`）、颜色启用/关闭两种情形（用例显式切换颜色状态，不依赖测试进程运行时的 TTY/环境判定）、前缀/正文/复位各阶段写入错误；仅用内存缓冲与本地错误注入 writer，不使用真实外部服务；不跳过旧用例、不放松断言。
- **R8 补充 Fprint/Fprintf 新行为文档（字节数含 ANSI、局部写失败行为、写失败后停止后续片段契约、兼容示例）**：`color.go` 中 `Color.Fprint` 与 `Color.Fprintf` 的公开 GoDoc（或 `README.md`）补充/完善新行为说明：① 启用颜色时返回 `n` 为实际写入字节数，含颜色启用前缀与复位序列的 ANSI 颜色码字节（禁用颜色时仅为内容字节）；② 发生局部写失败时的行为——任一局部写入（前缀/正文/复位）返回错误时，方法返回该错误与截至出错点的累计字节数（含出错片段字节）；③ 写失败后不再继续写后续片段的契约——任一局部写入失败后立即停止写入后续片段；④ 提供兼容示例（GoDoc 代码示例或 README 示例），说明与 `fmt.Fprint`/`fmt.Fprintf` 同签名 `(n int, err error)` 的兼容用法并体现颜色启用时 `n` 含 ANSI 字节。
- **R9 范围严格限定为文档/说明更新，不新增功能**：本轮改动范围严格限定为 `color.go` 公开 GoDoc（注释）或 `README.md` 的文档/说明更新，不新增、修改或删除任何功能逻辑（`color.go` 非注释代码、`color_test.go`、`go.mod`/`go.sum` 及所有公开方法/函数签名保持不变）。不生成 AB/CD TODO（用户未要求）；本地 review 与指定 UT 命令为后续阶段验收约束，仅在本需求/验收中记录。

## 验收点

| ID | 关联 | 描述 | 验证方式 |
| --- | --- | --- | --- |
| A1 | R1 | 四个写入方法：启用颜色时 `n == len(最终写入字节串)`（含 ANSI），禁用颜色时 `n == len(内容字节串)` | `bytes.Buffer`/`Output` 捕获实际内容，断言 `n == len(...)` |
| A2 | R2 | 复杂格式字符串下 `Fprintf` 的 `n` 等于输出字节长度 | 断言 `n` 与 `len(fmt.Fprintf 或 buf 输出)` 一致 |
| A3 | R2 | 多字节 UTF-8 内容下 `Fprintf` 的 `n` 等于字节数（`len`），与 rune 数的差被正确体现 | 断言 `n == len([]byte(output))`，可另断言 `n != utf8.RuneCountInString` |
| A4 | R3 | `Fprintf` 实际输出与 `fmt.Fprintf` 内容一致（启用颜色时内容被 ANSI 正确包裹，内容逐字节一致） | 比较 buf 内容与 ANSI 前缀 + `fmt.Fprintf` 内容 + 重置序列 |
| A5 | R2,R3 | `_test.go` 新增复杂格式与 UTF-8 的按字节计数用例，覆盖 `Fprintf` 及相关写入方法 | 测试文件存在对应断言，真实执行通过（ci_test 验证） |
| A6 | R4,R6 | 前缀写入失败：立即返回、正文/复位不被写入、返回错误等于注入的前缀错误；覆盖两种写入方式 | 错误注入 `io.Writer`/`Output`，断言无正文/复位字节且 `err` 一致 |
| A7 | R4,R6 | 正文写入失败：前缀已写入、复位不被写入、返回错误等于注入的正文错误；覆盖两种写入方式 | 让第二次局部写入失败，断言前缀已写、复位未写、`err` 一致 |
| A8 | R4,R6 | 复位写入失败：前缀与正文已写入、返回错误等于注入的复位错误；覆盖两种写入方式 | 让第三次局部写入失败，断言前缀/正文已写、`err` 一致 |
| A9 | R5 | 累计 `n` 含出错局部写入字节数：注入「先写 k 字节再失败」的 writer，断言 `n == 已完成片段字节 + k` | 分别在三种失败点断言累计值正确 |
| A10 | R5 | 成功路径字节计数语义不回退：无错误时 `n` 仍等于全部片段字节之和（与 A1 一致） | 既有按字节计数用例继续通过 |
| A11 | R4,R5,R6 | 低阶公开方法签名与模块依赖保持不变，改动范围仅限允许文件 | 审查改动范围；`SetWriter/UnsetWriter/Set/Unset` 及公开签名不变；`go.mod`/`go.sum` 未改 |
| A12 | R4,R5,R6 | `_test.go` 新增前缀/正文/复位任一失败即停、错误传播、累计 `n` 含出错片段字节的用例，覆盖两种写入方式 | 测试文件存在对应错误注入用例，真实执行通过（ci_test 验证） |
| A13 | R7 | 回归测试可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 发现并执行，退出码 0，不因非 TTY/NO_COLOR/TERM 被跳过或误判 | 以该 env 命令运行 go test，exit 0；用例显式控制颜色状态，不依赖运行时 TTY |
| A14 | R7 | `Fprint` 与 `Fprintf` 两个入口各有用例，分别覆盖颜色启用（输出含 ANSI 前后缀、`n` 含 ANSI 字节）与关闭（仅正文、`n` 为正文字节） | `color_test.go` 显式 `EnableColor`/`DisableColor` 并断言输出与 `n`；两分支均真实执行 |
| A15 | R7,R4,R5,R6 | `Fprint` 与 `Fprintf` 均覆盖前缀/正文/复位三个失败点（颜色启用时），断言遇错即停、返回首个错误、累计 `n` 含出错片段字节；两个入口 × 三个失败点全覆盖 | `failWriter` 等注入用例覆盖两入口各自三个失败点（补齐缺失的 Fprintf 前缀失败分支），断言 `err`/`n`/缓冲内容一致 |
| A16 | R7 | 不跳过旧用例、不放松断言、不使用真实外部服务：既有测试与断言保留并执行，无 `t.Skip`，仅内存缓冲与本地错误注入，无网络/外部进程/真实文件 IO | 审查 `color_test.go` 无 `t.Skip` 且未弱化断言，仅本地依赖；由 implement 范围与 ci_test rule_review 共同保证 |
| A17 | R8 | `color.go` 中 Fprint 与 Fprintf 的公开 GoDoc（或 README.md）明确说明：启用颜色时返回 `n` 为实际写入字节数（含颜色启用前缀与复位序列的 ANSI 颜色码字节），禁用颜色时 `n` 为内容字节数 | 审查 GoDoc/README 含上述字节数说明；由指定 UT 命令与既有按字节计数用例佐证 `n == len(实际写入字节)` |
| A18 | R8 | 说明发生局部写失败时的行为：任一局部写入（前缀/正文/复位）返回错误时，方法返回该错误与截至出错点的累计字节数（含出错片段字节） | 审查 GoDoc/README 明确写明任一局部写入出错即返回该错误与累计 `n`（含出错片段字节） |
| A19 | R8 | 说明写失败后不再继续写后续片段的契约：任一局部写入失败后立即停止写入后续片段（遇错即停） | 审查 GoDoc/README 明确写明失败后不再继续写后续片段 |
| A20 | R8 | 提供兼容示例：GoDoc 或 README 含 Fprint/Fprintf 用法示例，体现与 `fmt.Fprint`/`fmt.Fprintf` 相同签名 `(n int, err error)` 的兼容性，并说明/体现颜色启用时 `n` 含 ANSI 字节 | 审查 GoDoc/README 存在兼容用法示例，示例注释说明 `n` 含 ANSI 字节、错误按契约传播 |
| A21 | R9 | 范围限定验收：改动仅限 `color.go` 公开 GoDoc（注释）与/或 README.md，无功能逻辑变更（`color.go` 非注释代码、`color_test.go`、`go.mod`/`go.sum` 不变），不新增/修改功能；本地 review 与指定 UT 命令作为后续阶段验收约束记录 | 审查改动范围仅文档/注释变更；`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 与 rule_review 作为后续 ci_test 阶段验收约束；不生成 AB/CD TODO |
| A22 | R9 | 不生成 AB/CD TODO：本计划新增 TODO 均为文档更新类型，不含 ab_validate/cd_release 相关 TODO | 审查 plan.json todos 无 type 为 ab_validate/cd_release 的新增项；changes.jsonl 的 invalidated_nodes 不含 ab_validate/cd_release |

## 实现 TODO

| ID | 类型 | 摘要 | 依赖 | 完成条件 | 文件 |
| --- | --- | --- | --- | --- | --- |
| T1 | implement | Fprint/Print/Fprintf/Printf 返回字节计数 | — | 四个方法返回实际写入字节数（内容 + 启用颜色的 ANSI），不改公开签名 | color.go |
| T2 | implement | 保持 Fprintf 及相关写入方法输出内容不变 | T1 | 内容完全由 `fmt.Fprintf` 产出，仅包裹 ANSI，不重编码 UTF-8 | color.go |
| T3 | implement | 补充复杂格式与 UTF-8 按字节计数测试 | T1,T2 | 新增用例断言字节计数与内容一致，覆盖启用/禁用颜色 | color_test.go |
| T4 | implement | 更新公开 GoDoc（必要时 README）说明按字节语义 | T1,T2 | GoDoc 说明按字节计数并含 ANSI；不改低阶公开方法签名 | color.go, doc.go, README.md |
| T5 | implement | 前缀/正文/复位任一局部写入遇错即停并返回首个错误 | T1 | 依次执行三处局部写入并捕获每次 `(n, err)`，遇错即停并返回错误；不用 `defer` 无条件写复位；不改低阶公开签名 | color.go |
| T6 | implement | 累计 n 含出错局部写入字节数且成功路径不回退 | T5 | `n` = 已完成片段字节 + 出错片段实际写入字节；无错误时等于全部片段字节之和 | color.go |
| T7 | implement | 新增错误注入测试覆盖前缀/正文/复位失败与累计字节数 | T5,T6 | 覆盖三种失败点与两种写入方式，断言停写、错误传播、累计 n 正确；既有计数用例继续通过 | color_test.go |
| T8 | implement | 更新公开 GoDoc/README 说明遇错即停与累计字节数语义 | T5 | GoDoc 说明任一局部写入出错即停并返回该错误与截至出错点的累计字节数 | color.go, doc.go, README.md |
| T9 | implement | 为 Fprint/Fprintf 补充可被指定命令发现执行的回归测试（双入口、颜色启闭、各阶段错误） | — | 显式切换颜色启闭覆盖两入口内容与字节计数；颜色启用时覆盖两入口各自前缀/正文/复位三个失败点（补齐 Fprintf 前缀失败分支）；不修改既有测试/断言、不引入 `t.Skip`、不调用真实外部服务；仅改 color_test.go | color_test.go |
| T10 | implement | 更新 color.go 公开 GoDoc 或 README.md 补充 Fprint/Fprintf 新行为文档（字节数含 ANSI、局部写失败、遇错即停、兼容示例） | — | 补充/完善：启用颜色时 `n` 含 ANSI 颜色码字节、任一局部写入出错即返回该错误与累计 `n`（含出错片段字节）、写失败后不再继续写后续片段（遇错即停契约）、兼容用法示例（与 `fmt.Fprint`/`fmt.Fprintf` 同签名 `(n int, err error)`）；仅文档/注释变更，不改功能逻辑与签名，不生成 AB/CD TODO | color.go, README.md |

依赖图（无环）：

- 字节计数：`T1 → T2 → T3`，`T1/T2 → T4`
- 错误传播：`T1 → T5 → T6 → T7`，`T5 → T8`
- 回归测试（历史轮次）：`T9`（无新增依赖，验证既有 R4–R6 行为）
- 文档/说明更新（本轮新增）：`T10`（无新增依赖，仅改 color.go 公开 GoDoc 或 README.md）

## 约束

- 允许修改：`color.go`（写入方法 + GoDoc）、`color_test.go`、`doc.go`、`README.md`。
- 禁止修改：`go.mod`、`go.sum`（不得改动模块依赖）。
- 不得修改低阶公开方法签名（`SetWriter`、`UnsetWriter`、`Set`、`Unset` 等）及任何公开方法/函数签名。
- 不得改变 `Fprint`/`Fprintf`/`Print`/`Printf` 的格式化语义与输出内容。
- 前缀/正文/复位任一局部写入遇到错误时，必须立即停止后续片段写入并返回该错误，错误不得被吞掉或丢弃。
- 不得跳过旧用例或放松既有断言：不得使用 `t.Skip`/`t.Skipf`，不得删除、重命名或弱化既有测试用例及其断言。
- 不得使用真实外部服务：测试仅使用进程内内存缓冲（`bytes.Buffer`）与可注入错误的本地 writer，不得发起网络请求、启动外部进程或依赖真实文件系统 IO。
- 本轮范围严格限定为文档/说明更新：仅更新 `color.go` 公开 GoDoc 或 `README.md`，不新增/修改任何功能逻辑（`color.go` 非注释代码、`color_test.go`、`go.mod`/`go.sum` 保持不变），不生成 AB/CD TODO。
- 本地 review 与指定 UT 命令（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`）属于后续阶段验收约束，仅在本计划记录。

## 构建与测试

- 构建：`go build ./...`（本轮不执行模拟编译）
- 测试：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`（回归测试必须可由该命令发现并执行，exit 0）
- 覆盖率：`go test -cover ./...`（scope：package color；任务未给定阈值，ci_test 报告真实覆盖率）
- 本轮为文档/说明更新：本地 review 与指定 UT 命令（上述 env 命令）为后续阶段验收约束，ci_test 阶段执行 rule_review（审查仅文档/注释变更、无功能逻辑改动、范围限定）与 unit_test（使用上述 env 命令，exit 0）。

## 范围说明

本次新增文档/说明更新需求（R8/R9、A17–A22、T10），范围严格限定为文档/说明更新：本轮 implement 仅更新 `color.go` 公开 GoDoc 或 `README.md`，补充 `Color.Fprint` 与 `Color.Fprintf` 的新行为说明（启用颜色时实际写入字节数含 ANSI 颜色码、发生局部写失败时的行为、写失败后不再继续写后续片段的契约、兼容示例），不新增/修改任何功能逻辑（`color.go` 非注释代码、`color_test.go`、`go.mod`/`go.sum` 保持不变），不生成 AB/CD TODO。

本地 review 与指定 UT 命令（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`）为后续阶段验收约束，仅在本计划记录。既有需求 R1–R7、验收 A1–A16、TODO T1–T9 保持不变，其生产实现与测试已在工作区完成；本轮仅新增文档更新 T10。工作区 `color.go`/`color_test.go` 已含既有未提交改动，仅作现状记录；实现与验证由 implement/ci_test 阶段完成。
