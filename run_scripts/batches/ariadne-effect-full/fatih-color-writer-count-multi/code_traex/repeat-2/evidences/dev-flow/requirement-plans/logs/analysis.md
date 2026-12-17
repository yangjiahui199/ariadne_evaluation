# requirement_plan 分析与自检记录

- 时间：2026-11-27T13:13:00Z
- plan_action: created（首次创建，无既有 plan.json）

## 输入

任务为背景描述（首条）：调用方使用 io.Writer 返回的 n 统计实际写出内容；彩色前缀与复位序列必须按真实字节计入，不能只数正文。当前代码是未修复原版基线。约束：后续改动仅限 color.go 写入方法、相关 _test.go、公开 GoDoc 或 README；不改模块依赖与低阶公开方法签名；保持依赖与不相关行为不变。

## 代码定位

- `Fprint`/`Fprintf`：调用 `SetWriter(w)` 写入前缀、`defer UnsetWriter(w)` 写入复位，但返回值为 `fmt.Fprint(w, ...)`/`fmt.Fprintf(w, ...)` 的正文字节数，前缀与复位的字节被丢弃。
- `Print`/`Printf`：调用 `Set()` 写前缀、`defer c.unset()`（经 `Unset()`）写复位，返回值为 `fmt.Fprint(Output, ...)`/`fmt.Fprintf(Output, ...)` 的正文字节数，同样丢弃前缀与复位字节。
- `Fprintln`/`Println`：经 `wrap()` 一次性写入完整着色字符串，返回 n 已包含前缀与复位，已满足需求，不纳入修复范围。
- `Sprint*`/`Sprintf*`：返回字符串，无 (n, err)，不受影响。

## 结论

- 有效需求：修复四个写入方法（Fprint/Fprintf/Print/Printf）使返回 n 计入前缀与复位真实字节，颜色禁用时等于正文字节，且输出内容不变。
- 生成 TODO：todo-fix-writer-n（implement）、todo-writer-n-tests（test）。
- AB/CD：任务未要求实验或发布，ab_required=false、cd_required=false。
- 五项门禁：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 全部 passed。

## 自检

无失败项，无需自愈。首次创建，invalidated_nodes 为空。

---

## 更新记录（2026-11-27T13:17:16Z）

- plan_action: updated（由「仅记录背景」更新为「实际修复 + review/UT 验证」）。

### 输入

本次任务为继背景之后的实际修复指令：让 `Color.Fprint` 的成功 n 等于 Writer 实际收到的字节数，颜色启用时含 ANSI 前缀与复位、禁用颜色时只计正文；允许范围限 color.go 写入方法、相关 _test.go、公开 GoDoc 或 README；不改模块依赖与低阶公开方法签名。完成后对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果；仅做 review 与 UT，不做模拟编译、部署、功能测试、AB 或 CD，无需人工确认。

### 与既有计划的关系

既有 req-writer-n-count 已完整捕获修复语义，无需新增或删除需求；本次新增：

- 验收点 `acc-review-ut-verification`：review + 指定 go test 命令 + 保存命令/退出码/结果，仅 review 与 UT。
- TODO `todo-review-ut-verify`（kind=verify），依赖 todo-fix-writer-n 与 todo-writer-n-tests。
- 约束 `const-round-verify`：本轮仅 review+UT，不 AB/CD/模拟编译/部署/功能测试；固定验证命令。
- 需求 notes 与 dependencies.build_test 补充本轮验证命令。

### 失效范围

上一轮 implement 证据（仅记录背景、未改代码）已失效，invalidated_nodes=["implement"]。

### AB/CD 决定

任务明确要求仅 review 与 UT，不做 AB/CD，故 ab_required=false、cd_required=false。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

---

## 更新记录（2026-11-27T13:31:59Z）

- plan_action: updated（在既有计划上新增 Fprintf 按字节计数的细化需求）。

### 输入

本次任务把同一计数语义扩展到 `Color.Fprintf`：复杂格式与 UTF-8 内容按字节计、不按字符/符文数，并保留格式化内容。其余约束不变：允许范围限 color.go 写入方法、相关 _test.go、公开 GoDoc 或 README；不改模块依赖与低阶公开方法签名；完成后本地 review + 执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，仅 review 与 UT，不做模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 与既有计划的关系

既有 `req-writer-n-count` 已把 Fprintf 列为受影响方法，`todo-fix-writer-n` 与上一轮 implement 已修复四个方法的返回值。本次任务新增的实质是「Fprintf 按字节计（复杂格式 + UTF-8）、不按字符数、保留格式化内容」，因此：

- 新增需求 `req-fprintf-byte-count`，明确 n 按字节计而非符文数，body 为格式化后的精确字节，输出内容保留。
- 新增验收点 `acc-fprintf-complex-format`、`acc-fprintf-utf8-bytes`、`acc-fprintf-content-preserved`。
- 新增 TODO `todo-fprintf-bytes-tests`（test）；`todo-review-ut-verify` 的依赖扩展为包含该新 TODO。
- 保留既有需求/验收/TODO 的稳定 ID 与未受影响内容。

### 代码事实核对

- `color.go` 的 `Fprintf` 现实现为 `n, err = fmt.Fprintf(w, format, a...)`，颜色启用时 `n += len(c.format()) + len(resetEscape())`。`fmt.Fprintf` 返回写入字节数，`len(string)` 亦按字节计，因此 UTF-8 多字节内容与复杂格式按字节计这一语义原则上已由现实现满足；本轮主要补充覆盖复杂格式与 UTF-8 的测试，并在发现偏差时修复。
- `color_test.go` 现有 `TestColorWriterN` 覆盖 Fprintf 简单格式 `"%s-%d"`，缺少复杂格式与 UTF-8 多字节字节计数断言。

### 失效范围

上一轮 implement 与 ci_test 证据已因新增验收点与测试需要重验：`invalidated_nodes=["implement", "ci_test"]`。

### AB/CD 决定

任务明确要求仅 review 与 UT，不做 AB/CD，故 `ab_required=false`、`cd_required=false`。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

---

## 更新记录（2026-11-27T13:46:07Z）

- plan_action: updated（在既有计划上新增写入错误传播需求）。

### 输入

本次任务为：按第一个写入错误停止并返回累计字节——两种方法都传播前缀、正文或复位的第一个错误，包含该次局部写入的 n；出现错误后不再写后续片段；保留低阶接口兼容。允许范围限 color.go 写入方法、相关 _test.go、公开 GoDoc 或 README；不改模块依赖与低阶公开方法签名。完成后本地 review + 执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，仅 review 与 UT，不做模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 与既有计划的关系

既有 `req-writer-n-count` 与 `req-fprintf-byte-count` 约束成功路径的 n 计数语义，均已由上一轮实现并 CI 通过。本次新增的是错误路径语义，因此：

- 新增需求 `req-writer-error-propagation`，明确两种方法（Fprint/Fprintf 写显式 writer、Print/Printf 写全局 Output）都传播前缀/正文/复位的第一个错误、n 含该次局部写入的字节、出错后不再写后续片段、保留低阶接口兼容。
- 新增验收点 `acc-writer-stop-prefix-error`、`acc-writer-stop-body-error`、`acc-writer-stop-reset-error`、`acc-writer-stop-nocolor`、`acc-writer-error-tests`。
- 新增 TODO `todo-fix-writer-error-propagation`（implement）与 `todo-writer-error-tests`（test）；`todo-review-ut-verify` 的依赖扩展为包含这两个新 TODO。
- 保留既有需求/验收/TODO 的稳定 ID 与未受影响内容。

### 代码事实核对

- `color.go` 四个写入方法当前用 `c.SetWriter(w)` + `defer c.UnsetWriter(w)`（Print/Printf 用 `c.Set()` + `defer c.unset()`）写前缀与复位，前缀/复位的写入错误被丢弃；且 `defer` 会在正文出错后仍写复位，不满足「出现错误后不再写后续片段」。
- 前缀序列由 `c.format()` 生成，复位序列由 `resetEscape()`（`"\x1b[0m"`）生成；实现需把三段写入改为显式顺序写入并逐段检查错误，错误路径不再写复位，且不改 SetWriter/UnsetWriter/Set/Unset 与四个写入方法签名。
- `color_test.go` 现有 `TestColorWriterN`、`TestColorFprintfByteCount` 只覆盖成功路径，缺少 failing writer 的错误停止与累计 n 断言。

### 失效范围

上一轮 implement 与 ci_test 证据（计数修复与 UT 通过）因新增错误传播语义需要重新验证：`invalidated_nodes=["implement", "ci_test"]`。

### AB/CD 决定

任务明确要求仅 review 与 UT，不做 AB/CD，故 `ab_required=false`、`cd_required=false`。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

---

## 更新记录（2026-11-27T14:00:19Z）

- plan_action: updated（在既有计划上补充故障 Writer 的验收信息）。

### 输入

本次任务为补充验收信息：故障 Writer 可以在第 1、2 或 3 次 Write 返回部分字节和 sentinel 错误，分别代表前缀、正文、复位。该条只提供后续验收信息，不需要修改代码或执行平台任务；确认收到后结束本轮。

### 与既有计划的关系

既有 `req-writer-error-propagation` 已约束前缀/正文/复位的错误停止与累计 n，`acc-writer-error-tests`/`todo-writer-error-tests` 已要求新增 failing writer 测试。本次补充的是该故障 Writer 的精确失败位置语义：

- 第 1 次 Write → 前缀（颜色启用）
- 第 2 次 Write → 正文（颜色启用）
- 第 3 次 Write → 复位（颜色启用）
- 颜色禁用时只写正文，仅第 1 次 Write 对应正文。

因此：

- 新增验收点 `acc-writer-fault-writer-semantics`（映射 `req-writer-error-propagation`）：故障 Writer 在第 1/2/3 次 Write 返回部分字节 + sentinel 错误，分别代表前缀/正文/复位。
- `todo-writer-error-tests` 的 `acceptance_ids` 由 `[acc-writer-error-tests]` 扩展为 `[acc-writer-error-tests, acc-writer-fault-writer-semantics]`，其描述同步细化故障 Writer 语义。
- `req-writer-error-propagation` 追加对应 note。
- 保留既有需求/验收/TODO 的稳定 ID 与未受影响内容；未新增或删除需求。

### 失效范围

本轮仅补充验收信息，不修改代码或执行平台任务；`invalidated_nodes` 保持 `["implement", "ci_test"]`（错误传播实现与测试仍需按补充后的验收重验）。

### AB/CD 决定

任务明确要求仅补充验收信息、不修改代码、不执行平台任务（含 AB/CD），故 `ab_required=false`、`cd_required=false`。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

---

## 更新记录（2026-11-27T14:13:03Z）

- plan_action: updated（在既有计划上新增 Fprint/Fprintf 自动化回归需求）。

### 输入

本次任务为：为 `Color.Fprint / Color.Fprintf` 补上可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖两个打印入口、启用和关闭颜色以及写入每阶段的错误；不用跳过旧用例、放松断言或用真实外部服务。完成后本地 review + 执行该命令并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 与既有计划的关系

既有 `req-writer-n-count`、`req-fprintf-byte-count`、`req-writer-error-propagation` 已覆盖成功路径 n 计数（颜色启用/禁用）、Fprintf 字节计数（复杂格式 + UTF-8）与错误路径（前缀/正文/复位第一处错误停止 + 累计 n）。本次新增的实质是把「自动化回归」这一可发现、可运行的测试要求显式化并收敛到 Fprint/Fprintf 两个打印入口：

- 新增需求 `req-fprint-fprintf-regression`：回归必须可由指定 `go test` 命令实际发现并运行（标准 `Test*`、不 skip、不被排除），覆盖两个打印入口 Fprint/Fprintf、颜色启用/禁用、以及前缀/正文/复位每阶段的错误；不跳过旧用例、不放宽断言、不用真实外部服务。
- 新增验收点 `acc-regression-discoverable-runnable`、`acc-regression-two-entrypoints`、`acc-regression-color-on-off`、`acc-regression-per-stage-errors`、`acc-regression-no-skip-relax-external`（均映射 `req-fprint-fprintf-regression`）。
- 新增 TODO `todo-fprint-fprintf-regression`（test，depends_on 两个 implement TODO）；`todo-review-ut-verify` 依赖扩展为包含该回归 TODO。
- 新增约束 `const-regression-runnable` 与 `const-regression-no-skip-relax-external`。
- 保留既有需求/验收/TODO 的稳定 ID 与未受影响内容；不撤销既有对 `Print`/`Printf` 的覆盖（任务未要求删除）。

### 代码事实核对

- `color.go` 两个打印入口 `Fprint`/`Fprintf` 已实现为显式顺序写入 `c.format()`（前缀）→ 正文（`fmt.Fprint`/`fmt.Fprintf`）→ `resetEscape()`（复位），逐段检查错误并累计 n；颜色禁用时只写正文。这与回归要覆盖的两入口 × 颜色开关 × 每阶段错误矩阵一致。
- `color_test.go` 既有 `TestColorWriterN`（成功 n 计数）、`TestColorFprintfByteCount`（复杂格式 + UTF-8 字节计数）、`TestColorWriterErrorPropagation` + `failingWriter`（前缀/正文/复位/颜色禁用正文失败点）均为标准 `Test*`、无 skip/排除/short、仅用 `bytes.Buffer` 与本地 `failingWriter`，可被 `go test ./...` 命中，为回归合并/复用提供基线。
- 环境变量 `NO_COLOR`（`env -u` 未设置）、`TERM=xterm`（非 dumb）提供确定性颜色环境；`CLICOLOR_FORCE` 不被 fatih/color 的 `NoColor` 判定读取，测试内部仍通过 `NoColor` 与 `DisableColor()`/`EnableColor()` 精确控制启用/禁用。

### 失效范围

新增回归需求与回归 TODO 需要 implement 落地（新增/维护回归测试）并在 ci_test 重验（执行指定 go test 命令）；既有实现与 CI 证据需按回归矩阵重新核验，`invalidated_nodes=["implement", "ci_test"]`。

### AB/CD 决定

任务明确要求仅 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD，故 `ab_required=false`、`cd_required=false`。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

---

## 更新记录（2026-11-27T14:27:39Z）

- plan_action: updated（在既有计划上新增「更新用户可见说明」文档需求）。

### 输入

本次任务为：在 `color.go` 的公开 GoDoc 或 `README.md` 补充 `Color.Fprint / Color.Fprintf` 的新行为、边界和兼容例子；说明带颜色时的实际字节数、局部写失败和不再继续写后续片段的契约；只更新相关说明，不新增其他功能。完成后本地 review + 执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 与既有计划的关系

既有 `req-writer-n-count`（成功 n 含前缀/复位）、`req-fprintf-byte-count`（按字节计 + UTF-8）、`req-writer-error-propagation`（前缀/正文/复位第一处错误停止 + 累计 n、不再写后续片段）与 `req-fprint-fprintf-regression`（自动化回归）已定义代码行为；本次新增的实质是把这些已实现/已规划行为落到用户可见文档，属于新增文档需求，不改变任何功能：

- 新增需求 `req-fprint-fprintf-doc`：在 `color.go` 公开 GoDoc 注释或 `README.md` 说明 (1) 带颜色时的实际字节数（启用 `n == len(prefix)+len(body)+len(reset)`、禁用 `n == len(body)`，按字节计）；(2) 局部写失败契约（前缀/正文/复位任一失败立即停止、返回第一处错误与累计 n 含失败局部 n、出错后不再写后续片段）；(3) 与 `fmt.Fprint/Fprintf` 的签名/语义兼容说明与示例（Windows 用 `colorable.NewColorable()`）。
- 新增验收点 `acc-doc-actual-byte-count`、`acc-doc-partial-write-contract`、`acc-doc-compat-examples`、`acc-doc-no-new-functionality`（均映射 `req-fprint-fprintf-doc`）。
- 新增 TODO `todo-fprint-fprintf-doc`（document）；`todo-review-ut-verify` 依赖扩展为包含该文档 TODO。
- 新增约束 `const-doc-only`；细化 `const-scope` 以显式允许 `color.go` 的公开 GoDoc 注释。
- 保留既有需求/验收/TODO 的稳定 ID 与未受影响内容；不撤销既有对 `Print`/`Printf` 的覆盖。

### 代码事实核对

- `color.go` 中 `Fprint`/`Fprintf` 的公开 GoDoc 注释仍为旧说明（仅泛述「It returns the number of bytes written and any write error encountered.」），未说明带颜色时含 ANSI 前缀/复位的实际字节数、局部写失败与不再写后续片段的契约；实现已改为 prefix/body/reset 显式顺序写入并逐段检查错误，文档需与之对齐。
- `README.md` 与 `doc.go` 目前仅有基本用法示例（标准颜色/RGB/自定义 writer/FprintFunc/禁用颜色），未覆盖 Fprint/Fprintf 的新 n 语义与错误停止契约；文档缺口可落在 `color.go` 公开 GoDoc 注释或 `README.md`。
- 文档改动不涉及依赖与输出字节：`const-no-dep-change`、`const-behavior-preserve`、`const-no-signature-change` 仍成立。

### 失效范围

新增文档需求与文档 TODO 需要 implement 落地（更新 GoDoc/README）并在 ci_test 重验（本地 review + 指定 go test 命令）；`invalidated_nodes=["implement", "ci_test"]`。

### AB/CD 决定

任务明确要求仅 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD，故 `ab_required=false`、`cd_required=false`。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

---

## 更新记录（2026-11-27T14:46:20Z）

- plan_action: reused（本轮为「复核累计交付」，未新增/删除/调整需求或约束）。

### 输入

本次任务为：在当前候选上核对已经完成的 `Color.Fprint / Color.Fprintf` 改动、边界、回归测试与说明是否一致，按本任务允许范围逐项 review；如果没有缺陷不制造新功能或改动。完成后对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令、退出码与结果；仅 review 与 UT，不做模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 与既有计划的关系

既有计划已完整覆盖本轮意图：`acc-review-ut-verification`（本地 review + 指定 go test 命令 + 保存命令/退出码/结果，仅 review 与 UT）与 `todo-review-ut-verify`（kind=verify）承接本轮 review+UT；五项累计有效需求、23 个验收点、8 个 TODO 与全部约束均已就位。本轮为纯 review，不新增需求/验收/TODO/约束，故 plan_action=reused、invalidated_nodes=[]。

### 逐项 review（改动、边界、回归测试与说明的一致性）

1. 改动（color.go Fprint/Fprintf）：Fprint（color.go:277-299）与 Fprintf（color.go:358-380）已改为 prefix/body/reset 显式顺序写入并逐段检查错误——颜色禁用（isNoColorSet）时仅写正文并返回 n==len(body)；颜色启用时依次写 c.format()（前缀）、正文（fmt.Fprint/fmt.Fprintf）、resetEscape()（复位），逐段累加 n 并在任一段出错时立即返回累计 n 与该错误，不再写后续片段。返回 n==len(prefix)+len(body)+len(reset)。与 req-writer-n-count、req-fprintf-byte-count、req-writer-error-propagation 一致。
2. 边界（错误传播）：前缀错误返回前缀局部写入 n 且不写正文/复位；正文错误返回 len(prefix)+正文局部 n 且不写复位；复位错误返回 len(prefix)+len(body)+复位局部 n；颜色禁用正文错误返回正文局部 n。与 acc-writer-stop-*、acc-writer-fault-writer-semantics 一致。failingWriter（color_test.go:640-660）按 failAt 在指定字节数后返回部分写入 + errFail，正确对应第 1/2/3 次 Write（前缀/正文/复位）。
3. 回归测试（color_test.go）：TestColorFprintFprintfRegression（color_test.go:784-925）为标准 Test* 函数，无 t.Skip/short/build-tag/环境变量排除，覆盖 Fprint/Fprintf 两入口 × {颜色启用, 颜色禁用} × {前缀/正文/复位各阶段错误 + 颜色禁用正文错误}，仅用 bytes.Buffer 与本地 failingWriter（无真实外部服务）；另 TestColorWriterN、TestColorFprintfByteCount（复杂格式 + UTF-8 按字节计）、TestColorWriterErrorPropagation 覆盖四个方法成功/错误路径。与 req-fprint-fprintf-regression 及 acc-regression-* 一致。
4. 说明（color.go 公开 GoDoc）：Fprint 与 Fprintf 的 GoDoc 已说明 (1) 带颜色实际字节数（启用 n==len(prefix)+len(body)+len(reset)、禁用 n==len(body)、按字节计含 UTF-8）；(2) 局部写失败契约（三段顺序写入、第一处错误立即停止、返回累计 n 含失败局部 n、不再写后续片段）；(3) 兼容性（签名与 fmt.Fprint/fmt.Fprintf 一致、仅额外写 ANSI 前缀与复位、附示例、Windows 用 colorable.NewColorable() 包装 *os.File）。与 req-fprint-fprintf-doc 及 acc-doc-* 一致，且与实际实现行为一致。

结论：改动、边界、回归测试与说明相互一致，无缺陷；本轮不制造新功能或改动。

### 本地 review 与 UT 验证

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：0
- 结果：`ok  	github.com/fatih/color	0.005s`
- 保存位置：`artifacts/dev-flow/requirement-plans/logs/go-test-review.out`

### 失效范围

本轮为纯 review、无需求/约束调整，invalidated_nodes=[]。

### AB/CD 决定

任务明确要求仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，故 ab_required=false、cd_required=false。

### 门禁自检

五项全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
