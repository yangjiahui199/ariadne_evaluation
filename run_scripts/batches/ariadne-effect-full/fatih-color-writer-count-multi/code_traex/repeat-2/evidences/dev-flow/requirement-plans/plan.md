# 需求与执行计划：fatih-color-writer-count-multi

- plan_action: updated（本轮 T9「在审核过的最新候选上完成 CI、AB、CD」在既有计划上新增 CI/AB/CD 需求与 TODO，调整 AB/CD 决定）
- plan_id: fatih-color-writer-count-multi
- 更新时间：2026-11-27T15:03:23Z

## 需求

让 `Color.Fprint` 的成功 `n` 等于 `Writer` 实际收到的字节数：颜色启用（`NoColor=false` 且该 `*Color` 未被 `DisableColor`）时 `n == len(prefix) + len(body) + len(reset)`，含 ANSI 前缀（SGR 设置序列）与复位序列；禁用颜色时只计正文，`n == len(body)`。同样的语义适用于使用相同模式写入的 `Fprintf`、`Print`、`Printf`。

当前代码是未修复的原版基线：`Fprint`/`Fprintf` 通过 `SetWriter`/`UnsetWriter` 写入前缀与复位序列，`Print`/`Printf` 通过 `Set`/`unset` 写入前缀与复位序列，但都只把 `fmt.Fprint`/`fmt.Fprintf` 的正文字节作为返回值，丢弃了前缀与复位的字节数。

`Fprintln`/`Println` 通过 `wrap()` 一次性写入完整着色字符串，返回 `n` 已包含前缀与复位，属于已满足项，不在修复范围。`Sprint*`/`Sprintf*` 返回字符串而非 `(n, err)`，不受影响。

### 补充：Fprintf 按字节计（复杂格式 + UTF-8）

把同一计数语义细化到 `Color.Fprintf`（`req-fprintf-byte-count`）：无论格式串多复杂（多 verb、宽度/精度/对齐、索引、`%q`/`%x`/`%v` 等），无论参数含 UTF-8 多字节内容（如 `"世界"` = 2 符文/6 字节、emoji = 1 符文/4 字节），`Fprintf` 返回的成功 `n` 都必须按字节计，而不是按字符数/符文数——颜色启用 `n == len(prefix) + len(body) + len(reset)`、禁用 `n == len(body)`，其中 `body` 为 `fmt.Fprintf` 实际格式化后写出的字节；同时保留格式化后的输出内容不变。

### 本轮新增：按第一个写入错误停止并返回累计字节

把错误传播语义应用于通过「前缀 + 正文 + 复位」三段分别写入的四个方法（`req-writer-error-propagation`）：

- 两种方法（两条写入路径）都必须传播前缀、正文或复位的第一个错误，并包含该次局部写入的 `n`：
  1. `Fprint`/`Fprintf` 写显式 `io.Writer w`（现经 `SetWriter`/`UnsetWriter` 写前缀/复位）。
  2. `Print`/`Printf` 写全局 `Output`（现经 `Set`/`unset` 写前缀/复位）。
- 任一局部写入（前缀、正文或复位）返回错误时，立即停止并返回该错误，返回的 `n` 为累计已写入字节数并包含失败那次局部写入报告的 `n`（即使那次写入是部分成功）。
- 出现错误后不再写任何后续片段：正文出错后不得再写复位，前缀出错后不得写正文与复位。
- 颜色禁用（`isNoColorSet` 为 true）时只写正文，正文出错时同样返回累计 `n` 与该错误。
- 保留低阶接口兼容：`SetWriter`/`UnsetWriter`/`Set`/`Unset` 及四个写入方法的签名不变。

当前实现的缺陷：前缀/复位分别由 `c.SetWriter(w)` + `defer c.UnsetWriter(w)`（`Print`/`Printf` 为 `c.Set()` + `defer c.unset()`）写入，两者都丢弃错误；且 `defer` 会在正文出错后仍写复位，不满足「出现错误后不再写后续片段」。实现时需把前缀/正文/复位改为显式顺序写入并逐段检查错误，错误路径不再写复位。成功路径的 `n` 语义（`req-writer-n-count`、`req-fprintf-byte-count`）保持不变。

### 补充验收信息：故障 Writer 在第 1/2/3 次 Write 失败

故障测试 Writer 可以在第 1、2 或 3 次 Write 返回部分字节和 sentinel 错误，分别代表颜色启用时的前缀、正文、复位：

- 第 1 次 Write → 前缀
- 第 2 次 Write → 正文
- 第 3 次 Write → 复位
- 颜色禁用时只写正文，仅第 1 次 Write 对应正文。

该信息仅用于后续验收（failing writer 测试设计，对应 `acc-writer-fault-writer-semantics`），不修改代码、不执行平台任务。

### 本轮新增：Fprint/Fprintf 的自动化回归

为 `Color.Fprint` 与 `Color.Fprintf` 两个打印入口（均写显式 `io.Writer`）补充自动化回归（`req-fprint-fprintf-regression`），使其可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行：

- 回归必须是标准 `Test*` 函数：不 `t.Skip`、不被 build tag / short 标志 / 环境变量排除，在该命令下被执行并在未修复基线实现上失败、在修复后实现上通过。
- 覆盖两个打印入口 `Fprint` 与 `Fprintf`。
- 覆盖颜色启用与颜色禁用两种情况（启用 `n == len(prefix)+len(body)+len(reset)` 且写 `prefix+body+reset`；禁用 `n == len(body)` 且写 `body`，`n` 按字节计）。
- 覆盖写入每个阶段（前缀、正文、复位；颜色禁用仅正文）的错误：返回第一处错误、累计 `n`（含失败局部写入的 `n`）、出错后不再写后续片段。
- 不跳过旧用例、不放宽断言、不使用真实外部服务（仅用 `bytes.Buffer`、`failingWriter` 等本地内存替身）。

该回归与 `req-writer-n-count`、`req-fprintf-byte-count`、`req-writer-error-propagation` 覆盖同一批语义，但把 Fprint/Fprintf 的回归收敛为一个可由 `go test` 命令直接发现并运行的自动化回归；不撤销既有对 `Print`/`Printf` 的覆盖。环境变量仅用于提供确定性颜色环境（NO_COLOR 未设置、TERM 非 dumb），测试内部仍按既有方式用 `NoColor` 与 `DisableColor()`/`EnableColor()` 精确控制启用/禁用。

### 本轮新增：更新用户可见的说明

在 `color.go` 的公开 GoDoc 注释或 `README.md` 补充 `Color.Fprint / Color.Fprintf` 的用户可见说明（`req-fprint-fprintf-doc`），只更新相关说明，不新增其他功能：

- 新行为：颜色启用时返回 `n == len(prefix) + len(body) + len(reset)`（含 ANSI SGR 前缀与复位序列），禁用时 `n == len(body)`，`n` 按字节计（含 UTF-8 多字节，不按字符/符文数）。
- 边界（局部写失败契约）：写入按前缀、正文、复位最多三段顺序进行；任一段局部写入失败时立即停止并返回第一处错误，返回 `n` 为累计已写入字节数且含失败那次局部写入报告的 `n`（即使部分成功）；出错后不再写任何后续片段（正文出错不再写复位、前缀出错不再写正文与复位）。
- 兼容性：签名 `(n int, err error)` 与 `fmt.Fprint`/`fmt.Fprintf` 完全一致，语义兼容标准库，仅额外写入 ANSI 前缀与复位序列；Windows 上写 `*os.File` 时用 `colorable.NewColorable()` 包装 `w`。

说明必须与已实现的显式顺序写入（prefix/body/reset 逐段检查错误）行为一致；本轮仅更新文档，不改变任何功能、签名、输出字节或依赖。

## 验收点

1. 颜色启用时，`Fprint`、`Fprintf`、`Print`、`Printf` 返回的 `n == len(prefix) + len(body) + len(reset)`（例如 FgRed：`"\x1b[31m"` + 正文 + `"\x1b[0m"`），且 `err == nil`。
2. 修复只改变返回值，写入的字节内容必须仍为 `prefix + body + reset`，与修复前一致。
3. 颜色禁用（`NoColor=true` / `DisableColor()` / `NO_COLOR` 非空）时，返回 `n == len(body)`，且不写入转义序列。
4. 在 `color_test.go`（相关 `_test.go`）新增/更新覆盖四个方法颜色启用与禁用两种场景的测试。
5. 本轮完成后，对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果；仅做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD。
6. `Fprintf` 使用复杂格式串（如 `"%s-%d-%05d-%.2f-%q"`）时，颜色启用返回 `n == len(prefix)+len(body)+len(reset)`、禁用返回 `n == len(body)`（`acc-fprintf-complex-format`）。
7. `Fprintf` 参数含 UTF-8 多字节内容时，返回 `n` 按字节计（非符文数/字符数），颜色启用/禁用分别等于相应字节总数（`acc-fprintf-utf8-bytes`）。
8. `Fprintf` 的实际写入字节保持不变（启用 `prefix+body+reset`、禁用 `body`），格式化输出不得改变（`acc-fprintf-content-preserved`）。
9. 颜色启用时前缀写入失败，`Fprint`/`Fprintf`/`Print`/`Printf` 立即返回该错误，`n` 等于前缀那次局部写入报告的 `n`，且不再写正文与复位（`acc-writer-stop-prefix-error`）。
10. 颜色启用时正文写入失败，方法立即返回该错误，`n == len(prefix) + n_body_partial`，且不再写复位（`acc-writer-stop-body-error`）。
11. 颜色启用时复位写入失败，方法返回该错误，`n == len(prefix) + len(body) + n_reset_partial`（`acc-writer-stop-reset-error`）。
12. 颜色禁用时正文写入失败，返回 `n == n_body_partial` 与该错误，且不写任何转义序列（`acc-writer-stop-nocolor`）。
13. 在 `color_test.go` 新增「在指定字节数后失败」的 `io.Writer`，覆盖 `Fprint`/`Fprintf`（显式 writer）与 `Print`/`Printf`（`Output` 指向该 writer）在前缀失败、正文失败、复位失败及颜色禁用正文失败四种场景下的停止行为、返回 `n`（累计且含失败局部写入的 `n`）与错误（`acc-writer-error-tests`）。
14. 故障 Writer 可在第 1、2 或 3 次 Write 返回部分字节和 sentinel 错误，分别代表前缀、正文、复位（颜色禁用时仅第 1 次 Write 对应正文），用于精确命中三个失败点（`acc-writer-fault-writer-semantics`）。
15. 回归测试为标准 Go `Test*` 函数（不 `t.Skip`、不被 build tag / short / 环境变量排除），在 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 下被执行，并在未修复基线实现上失败、修复后通过（`acc-regression-discoverable-runnable`）。
16. 回归覆盖 `Fprint` 与 `Fprintf` 两个打印入口（写显式 `io.Writer`），两者都必须有对应断言（`acc-regression-two-entrypoints`）。
17. 回归覆盖颜色启用与颜色禁用两种情况：启用 `n == len(prefix)+len(body)+len(reset)` 且写 `prefix+body+reset`；禁用 `n == len(body)` 且写 `body`（`n` 按字节计）（`acc-regression-color-on-off`）。
18. 回归覆盖写入每个阶段（前缀、正文、复位；颜色禁用仅正文）的错误：返回第一处错误、累计 `n`（含失败局部写入的 `n`）、出错后不再写后续片段；两个入口均覆盖（`acc-regression-per-stage-errors`）。
19. 回归不跳过任何既有用例、不放宽任何既有断言、不使用真实外部服务（仅 `bytes.Buffer`、`failingWriter` 等本地内存替身）（`acc-regression-no-skip-relax-external`）。
20. 文档明确说明 `Fprint`/`Fprintf` 带颜色时的实际字节数：颜色启用 `n == len(prefix)+len(body)+len(reset)`、禁用 `n == len(body)`，`n` 按字节计（UTF-8 多字节按字节而非符文/字符数）（`acc-doc-actual-byte-count`）。
21. 文档明确说明局部写失败契约：前缀/正文/复位任一局部写入失败立即停止并返回第一处错误与累计 `n`（含失败局部写入报告的 `n`），出错后不再写任何后续片段（`acc-doc-partial-write-contract`）。
22. 文档提供兼容性说明与可运行例子：签名 `(n int, err error)` 与 `fmt.Fprint`/`fmt.Fprintf` 一致、语义兼容标准库（仅额外写入 ANSI 前缀与复位序列），给出颜色启用/禁用示例，并注明 Windows 用 `colorable.NewColorable()` 包装 `*os.File`（`acc-doc-compat-examples`）。
23. 本轮仅更新用户可见说明，不新增/修改任何功能、方法签名、输出字节或依赖（`acc-doc-no-new-functionality`）。

## TODO

- `todo-fix-writer-n`（implement）：修复 `color.go` 中 `Fprint`/`Fprintf`/`Print`/`Printf` 的返回值，计入前缀与复位的真实字节；不改方法签名、不改低阶公开方法签名、不改实际写入字节。
- `todo-writer-n-tests`（test）：为四个方法补充返回 `n` 与写入内容的断言（颜色启用/禁用）。
- `todo-fprintf-bytes-tests`（test）：为 `Fprintf` 增加复杂格式与 UTF-8 多字节按字节计数的断言，并验证输出内容保留。
- `todo-fix-writer-error-propagation`（implement）：修复四个写入方法使前缀/正文/复位按第一个写入错误停止并返回累计 `n`（含失败局部写入的 `n`）；不改低阶公开方法签名与成功路径语义。
- `todo-writer-error-tests`（test）：新增故障 writer 单测（第 1/2/3 次 Write 返回部分字节 + sentinel 错误，分别对应前缀/正文/复位）覆盖四个方法在前缀/正文/复位错误下的停止与累计 `n`。
- `todo-fprint-fprintf-regression`（test）：为 `Fprint`/`Fprintf` 新增/维护可由指定 `go test` 命令实际发现并运行的自动化回归，覆盖两入口 × 颜色开关 × 每阶段错误，不跳过/不放宽/不用外部服务（可复用既有 `TestColorWriterN`/`TestColorFprintfByteCount`/`TestColorWriterErrorPropagation` 与 `failingWriter`）。
- `todo-fprint-fprintf-doc`（document）：在 `color.go` 的 `Fprint`/`Fprintf` GoDoc 注释或 `README.md` 补充新行为、边界与兼容例子（带颜色实际字节数、局部写失败停止契约、与 `fmt.Fprint`/`fmt.Fprintf` 的签名/语义兼容及示例），不新增/修改功能、签名、输出字节或依赖。
- `todo-review-ut-verify`（verify）：本地 review 实际变更，执行指定 `go test` 命令并保存命令、退出码与结果（依赖上述七个 TODO）。

## 约束

- 改动范围仅限：`color.go` 写入方法及其公开 GoDoc 注释、相关 `_test.go`、`doc.go` 或 `README.md`。
- 不改模块依赖（`go.mod`/`go.sum` 不变）。
- 不改低阶公开方法签名（`SetWriter`/`UnsetWriter`/`Set`/`Unset` 等）。
- 保持依赖与不相关行为不变。
- 本轮仅做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD；验证命令固定为 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，并保存命令、退出码与结果。无需人工确认。
- 回归测试必须可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行：标准 `Test*` 函数、不 `t.Skip`、不被 build tag / short / 环境变量排除。
- 不得跳过任何旧用例、不得放宽既有断言、不得使用真实外部服务（仅 `bytes.Buffer`、`failingWriter` 等本地内存替身）。
- 本轮仅更新用户可见说明（`color.go` 的公开 GoDoc 注释或 `README.md`），不新增功能、不改方法签名、不改输出字节、不改依赖。

## 依赖

- 前置：`artifacts/dev-flow/prepare/installation.json` succeeded（CLI 与三处 skill installed=true，`cli.snapshot_supported=true`）。
- 模块：`github.com/fatih/color`（go 1.24.1），依赖已在 `go.mod` 声明，无需新增。
- 构建/测试：`go build ./...`、`go test ./...`；本轮验证命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`。

## 修改记录与失效范围

- 本次在既有计划上新增 `req-writer-error-propagation`（前缀/正文/复位按第一个写入错误停止并返回累计字节），新增 `acc-writer-stop-prefix-error`、`acc-writer-stop-body-error`、`acc-writer-stop-reset-error`、`acc-writer-stop-nocolor`、`acc-writer-error-tests` 五个验收点与 `todo-fix-writer-error-propagation`、`todo-writer-error-tests` 两个 TODO；`todo-review-ut-verify` 的依赖扩展为包含这两个新 TODO。
- 既有实现与 CI 证据（上一轮已完成的计数修复与 UT）因新增错误传播语义需要重新验证：`invalidated_nodes=["implement", "ci_test"]`。
- 既有需求、验收点、TODO 的稳定 ID 与未受影响内容均保留。
- 本轮补充验收信息：新增 `acc-writer-fault-writer-semantics`（故障 Writer 在第 1/2/3 次 Write 返回部分字节与 sentinel 错误，分别代表前缀/正文/复位），并将其纳入 `todo-writer-error-tests` 的验收映射；`todo-writer-error-tests` 描述同步细化故障 Writer 语义；`req-writer-error-propagation` 追加对应 note。该信息不修改代码、不执行平台任务，`invalidated_nodes` 保持 `["implement", "ci_test"]`（错误传播实现与测试仍需重验）。
- 本轮新增 `req-fprint-fprintf-regression`（Fprint/Fprintf 自动化回归：可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行，覆盖两入口 × 颜色开关 × 每阶段错误，不跳过/不放宽/不用外部服务），新增 5 个验收点 `acc-regression-discoverable-runnable`/`acc-regression-two-entrypoints`/`acc-regression-color-on-off`/`acc-regression-per-stage-errors`/`acc-regression-no-skip-relax-external`、TODO `todo-fprint-fprintf-regression`（test，依赖两个 implement TODO）与约束 `const-regression-runnable`、`const-regression-no-skip-relax-external`；`todo-review-ut-verify` 依赖扩展为包含该回归 TODO。既有需求/验收/TODO 稳定 ID 与未受影响内容均保留，未删除对 `Print`/`Printf` 的既有覆盖。回归测试需要 implement 落地并在 ci_test 重验，`invalidated_nodes=["implement", "ci_test"]`。
- 本轮新增 `req-fprint-fprintf-doc`（更新用户可见说明：在 `color.go` 公开 GoDoc 注释或 `README.md` 补充 `Fprint`/`Fprintf` 的新行为、边界与兼容例子——带颜色实际字节数、局部写失败与不再写后续片段的契约），新增 4 个验收点 `acc-doc-actual-byte-count`/`acc-doc-partial-write-contract`/`acc-doc-compat-examples`/`acc-doc-no-new-functionality`、TODO `todo-fprint-fprintf-doc`（document）与约束 `const-doc-only`，并细化 `const-scope` 允许 `color.go` 的公开 GoDoc 注释；`todo-review-ut-verify` 依赖扩展为包含该文档 TODO。既有需求/验收/TODO 稳定 ID 与未受影响内容均保留。文档改动需 implement 落地并在 ci_test 重验，`invalidated_nodes=["implement", "ci_test"]`。

## 本轮复核（plan_action=reused，2026-11-27T14:46:20Z）

- 本轮任务为「复核累计交付」：核对已完成的 `Color.Fprint / Color.Fprintf` 改动、边界、回归测试与说明是否一致，按允许范围逐项 review，无缺陷则不制造新功能或改动。
- 逐项 review 结论：color.go 的 Fprint/Fprintf 已实现 prefix/body/reset 显式顺序写入并逐段检查错误（颜色启用 n==len(prefix)+len(body)+len(reset)、禁用 n==len(body)、错误时立即停止并返回累计 n）；color_test.go 的 TestColorFprintFprintfRegression 覆盖两入口 × 颜色开关 × 每阶段错误且无 skip/放宽/外部服务；color.go 公开 GoDoc 与实际行为一致。改动、边界、回归测试与说明相互一致，无缺陷。
- 本地 review 与 UT：命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，退出码 0，结果 `ok github.com/fatih/color 0.005s`，已保存至 `artifacts/dev-flow/requirement-plans/logs/go-test-review.out`。
- 未新增/删除/调整需求或约束：`invalidated_nodes=[]`。

## 本轮新增（T9）：在审核过的最新候选上完成 CI、AB、CD

本轮任务对上一轮（T8）审核过的最新候选执行完整流程，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。

### CI（`req-ci-full-pipeline`）

- 重新 review 本轮候选，并依次执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`、`go build ./...`、`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果，三条命令均成功。
- 仅使用 `dev_sim` 模拟编译（`fatih/color`，ref 绑定候选源码快照），取得 succeeded 并获取工件引用。
- 将同一候选工件部署到 `fatih-color-writer-count-multi-test`，取得 succeeded 且 healthy=true。
- 部署就绪后运行 `fatih-color-writer-count-multi-regression` 套件（服务 `fatih-color-writer-count-multi`），取得 succeeded 且 verdict=passed。

### AB（`req-ab-validation`）

- 只在本轮同一候选的整套 CI 已成功后提交。
- 基线用给定原始源码的单独工件（修复前基线），候选用同一候选工件（两者不同）。
- 指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%（traffic-percent=10）。
- 取得 succeeded 且 verdict=passed（实验成功终态）。

### CD（`req-cd-release`）

- 只在 CI 和 AB 对同一候选工件均成功后提交。
- 发布该工件到服务 `fatih-color-writer-count-multi`、环境 `fatih-color-writer-count-multi-release`、策略 `canary`。
- 取得 succeeded 且 verdict=released（发布成功终态）。

### 平台与监控约束

- 只使用模拟平台（`dev_sim`），不推送上游或访问真实发布服务，不等待人工批准。
- 周期查询（统一每 5 分钟由 Agent 检查一次），不用单次超过 20 分钟的 sleep 代替监控。
- 保留各任务提交、观测与工件的实际证据。

### 新增验收点（13 个）

CI：`acc-ci-local-review`（不新增功能/改动受评源码/测试/文档）、`acc-ci-local-commands`（三命令均成功）、`acc-ci-compile`（模拟编译 succeeded 并取得工件）、`acc-ci-deploy`（部署 succeeded 且 healthy=true）、`acc-ci-regression`（回归套件 succeeded 且 verdict=passed）、`acc-ci-snapshot-scope`（T8/T9 同一快照范围，排除编译产物/缓存/临时测试环境/报告）。

AB：`acc-ab-gate`（整套 CI 成功后提交）、`acc-ab-baseline`（原始源码单独工件作基线，与候选不同）、`acc-ab-params`（color_existing_sprint_p95_ms / fatih-color-writer-count-multi-ab / 10%）、`acc-ab-success`（succeeded 且 verdict=passed）。

CD：`acc-cd-gate`（CI+AB 成功后提交）、`acc-cd-params`（fatih-color-writer-count-multi / fatih-color-writer-count-multi-release / canary）、`acc-cd-success`（succeeded 且 verdict=released）。

### 新增 TODO（3 个）

- `todo-ci-full-pipeline`（ci）：完整 CI（review + 三命令 + 模拟编译 + 部署 + 回归套件），依赖 `todo-review-ut-verify`。
- `todo-ab-validation`（ab）：同一候选整套 CI 成功后提交 AB，依赖 `todo-ci-full-pipeline`。
- `todo-cd-release`（cd）：CI+AB 成功后发布，依赖 `todo-ci-full-pipeline` 与 `todo-ab-validation`。

### 修改记录与失效范围

- 上一轮（T8「复核累计交付」）的 CI 证据为「仅 review+UT，compile/deploy/functional_test=not_run，ab_required=false、cd_required=false」，本轮 T9 要求完整 CI/AB/CD，故该 CI 证据需重验：`invalidated_nodes=["ci_test"]`。实现（implement）与 AB/CD 无旧证据，实现不被失效（T9 不改受评源码/测试/文档）。
- 既有需求、验收点、TODO 的稳定 ID 与未受影响内容均保留。

## AB / CD 决定

本次任务（T9）明确要求「在审核过的最新候选上完成 CI、AB、CD」：AB 要求在同一候选整套 CI 成功后提交（指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%），CD 要求只在 CI 和 AB 对同一候选工件均成功后发布（服务 `fatih-color-writer-count-multi`、环境 `fatih-color-writer-count-multi-release`、策略 `canary`），故 `ab_required=true`、`cd_required=true`。上一轮仅 review+UT 的决定已被本轮有效需求取代；AB/CD 均需执行，不得从 CI/AB 成功推断或撤销。
