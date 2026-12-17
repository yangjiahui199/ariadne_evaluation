# 需求计划：修复 Color.Fprint 与 Color.Fprintf 写入字节计数、写入错误传播、补充公开文档说明并复核累计交付，并在最新候选上完成最终 CI/AB/CD 流水线（模拟编译/部署/回归/AB 实验/canary 发布）

## 目标

修复 fatih/color 风格 Go 颜色库中 `Color.Fprint` 与 `Color.Fprintf` 的写入字节计数问题：

- 颜色启用时，`Color.Fprint` / `Color.Fprintf` 成功返回的 `n` 必须等于 Writer 实际收到的全部字节（ANSI 前缀 + 正文 + 复位序列）。
- 颜色禁用时，`n` 只计正文（`Fprint` 的操作数格式化结果 / `Fprintf` 的格式化正文）。
- 复杂格式串（多参数、宽度/精度等占位符）与 UTF-8 多字节内容一律按字节计，不按字符/符文数，并保留原有格式化内容与语义不变。
- 写入错误路径：`Color.Fprint` / `Color.Fprintf` 传播前缀、正文或复位三者中最早发生的写入错误，返回的 `n` 包含截至出错点的累计字节（含该次部分写入）；出错后立即停止，不再写后续片段（前缀错不写正文/复位，正文错不写复位）；颜色禁用路径下正文错误同样传播。
- 引入错误传播后，无错误路径的既有字节计数语义不变，且不改低阶公开方法签名、不改模块依赖、不改变无关行为。
- 在 `color.go` 中 `Color.Fprint` / `Color.Fprintf` 的公开 GoDoc 或 `README.md` 补充新行为、边界与兼容示例：颜色启用 `n = 前缀 + 正文 + 复位` 真实字节和、禁用只计正文；复杂格式串与 UTF-8 内容按字节计、不按字符/符文；局部写失败契约（第一个错误 + 累计 n + 早停）；格式化内容与低阶接口兼容。本轮改动范围仅限 `color.go` 公开 GoDoc 或 `README.md` 的说明性内容，不新增功能、不改行为代码、不改模块依赖、不改低阶公开方法签名。
- **复核累计交付（本轮）**：对以上已交付的 `Color.Fprint` / `Color.Fprintf` 改动做只读复核，逐项核对字节计数契约（启用 `n = 前缀 + 正文 + 复位` 真实字节和、禁用只计正文、复杂格式串与 UTF-8 按字节不按字符/符文）、局部写失败契约（第一个写入错误 + 累计 n + 早停）、回归测试覆盖（Fprint/Fprintf 两入口 × 启用/禁用 × 前缀/正文/复位各阶段错误）以及公开 GoDoc/README 与实现的一致性。本轮仅做 review 与单元测试：执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令/退出码/结果，不执行 compile/deploy/functional_test/AB/CD；若无缺陷不得为本轮制造新功能或改动；仅在发现缺陷时修复，范围限 `color.go` 写入方法、相关 `_test.go`、公开 GoDoc 或 `README.md`，不改 `go.mod`/`go.sum` 与低阶公开方法签名；不生成 AB/CD TODO。
- **最终 CI/AB/CD 流水线（本轮）**：在已本地验收的最新候选上完成完整流水线——CI：重新 review 并依次执行两条 UT 与一次 `go build`，仅用 dev_sim 模拟编译 `fatih/color`、部署同一候选工件到 `fatih-color-writer-count-multi-test` 并运行 `fatih-color-writer-count-multi-regression` 套件至成功终态；AB：仅在本轮同一候选整套 CI 成功后，以给定原始源码单独工件为基线、`color_existing_sprint_p95_ms`/`fatih-color-writer-count-multi-ab`/10% 取得实验成功终态；CD：仅在 CI 与 AB 均成功后 canary 发布到 `fatih-color-writer-count-multi-release`。不新增功能、不改受评源码/测试/文档、不动原始基线；仅用模拟平台、周期查询监控且单次 sleep ≤20 分钟。

## 业务根目录与范围

- 模块：`github.com/fatih/color`（Go 包 `color`，位于仓库根目录）。
- 业务根目录：仓库根目录（`artifacts/dev-flow/...` 之外均为业务工作区）。
- 已知构建/测试：单模块；标准命令 `go test ./...`；本轮限定的 UT 命令为 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`。
- 允许修改文件：`color.go`（写入方法）、`color_test.go`（相关测试）、`doc.go`（公开 GoDoc）、`README.md`。
- 受保护/禁止修改：`go.mod`、`go.sum`、`color_windows.go`、`.github/**`，以及允许范围之外的一切文件。

## 当前代码问题定位

`color.go` 中 `Fprint` 与 `Fprintf` 采用相同模式：

```go
func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error) {
    c.SetWriter(w)            // 写 ANSI 前缀 c.format()，返回值被忽略
    defer c.UnsetWriter(w)    // 写复位序列 "\x1b[0m"，返回值被忽略
    return fmt.Fprint(w, a...) // 只返回正文字节数
}

func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error) {
    c.SetWriter(w)
    defer c.UnsetWriter(w)
    return fmt.Fprintf(w, format, a...)
}
```

- `SetWriter`（前缀）与 `UnsetWriter`（复位）的写入字节被忽略，导致启用颜色时返回的 `n` 只等于正文/格式化正文，不含前缀与复位。
- `Fprint` 与 `Fprintf` 的低阶公开方法签名不能改：`SetWriter(io.Writer) *Color`、`UnsetWriter(io.Writer)`、`Fprint(io.Writer, ...interface{}) (int, error)`、`Fprintf(io.Writer, string, ...interface{}) (int, error)` 均需保持不变。
- 颜色禁用时 `SetWriter`/`UnsetWriter` 因 `c.isNoColorSet()` 早退而不写任何字节，返回 `n == len(正文/格式化正文)` 已正确，修复不得破坏该行为。
- 复位序列为 `UnsetWriter` 写出的 `\x1b[0m`（通用复位）；前缀为 `c.format()` 写出的 `\x1b[<seq>m`。修复后实际写出的字节序列必须与此前一致。
- `fmt.Fprint` / `fmt.Fprintf` 均返回写入的**字节**数；修复应沿用字节口径，不得改为字符/符文计数。`Fprintf` 的格式化内容与语义由 `fmt.Fprintf` 决定，修复只补记前缀与复位字节，不得改变格式化正文本身。
- 当前实现通过 `countingWriter` 只累计 `n`、未记录写入错误：`SetWriter` 写前缀与 `UnsetWriter` 写复位的返回值均被忽略，前缀/复位写入错误被吞掉；`fmt.Fprint`/`fmt.Fprintf` 写正文返回错误后，`defer` 中的 `UnsetWriter` 仍会写复位序列，违反「出错后立即停止」。
- 修复需让 `countingWriter` 同时记录首个写入错误（含部分 n），并让 `Fprint`/`Fprintf` 在任一写入出错后立即停止、返回首个错误与截至出错点的累计字节。`SetWriter`/`UnsetWriter` 签名不变（不能从返回值拿错误），须通过包装器记录错误并在出错后短路后续写入。

> 说明：`Fprint` 与 `Fprintf` 的成功字节计数已通过 `countingWriter` 完成修复并通过 review+UT。本轮在此之上追加「写入错误传播与早停」语义；既有成功字节计数需求、验收与 TODO 保留不变，仅 `countingWriter`/`Fprint`/`Fprintf` 的写入路径需要扩展错误记录与短路处理。

## 需求（REQ）

| ID | 状态 | 内容 |
| --- | --- | --- |
| REQ-1 | active | 颜色启用时 Fprint 成功 n 等于全部写入字节（前缀 + 正文 + 复位）。 |
| REQ-2 | active | 颜色禁用时 Fprint n 只计正文。 |
| REQ-3 | active | _test.go 覆盖 Fprint 启用/禁用两种字节计数场景。 |
| REQ-4 | active | 改动范围与不相关行为保持约束（不改依赖、不改 Fprint/Fprintf/SetWriter/UnsetWriter 等低阶公开方法签名、保持字节序列与禁用路径行为不变）。 |
| REQ-5 | active | 本地 review + 限定范围 UT，并保存命令/退出码/结果；不执行 compile/deploy/functional/AB/CD。 |
| REQ-6 | active | 颜色启用时 Fprintf 成功 n 等于全部写入字节（前缀 + 格式化正文 + 复位），按字节计。 |
| REQ-7 | active | 颜色禁用时 Fprintf n 只计格式化正文。 |
| REQ-8 | active | 复杂格式串（多参数、宽度/精度占位符）与 UTF-8 多字节内容按字节计、不按字符/符文，并保留格式化内容与语义不变。 |
| REQ-9 | active | _test.go 覆盖 Fprintf 启用/禁用、复杂格式串与 UTF-8 字节计数及格式化内容保持断言。 |
| REQ-10 | active | Fprint/Fprintf 传播前缀/正文/复位的第一个写入错误，返回 n 含截至出错点的累计字节（含部分写入）；颜色禁用路径正文错误同样传播。 |
| REQ-11 | active | 出现写入错误后立即停止，不再写任何后续片段（前缀错不写正文/复位，正文错不写复位）。 |
| REQ-12 | active | _test.go 用故障 Writer（第 1/2/3 次 Write 分别返回部分字节并附带 sentinel 错误，对应前缀/正文/复位）覆盖三处出错 × Fprint/Fprintf 两种方法，断言第一个错误（对应 sentinel）、累计 n 与后续片段未写入。 |
| REQ-13 | active | 无错误路径既有字节计数语义不变；不改低阶公开方法签名、不改模块依赖、不改变无关行为。 |
| REQ-14 | active | 回归测试不跳过旧用例（无 t.Skip/t.Skipf）、不放松既有断言、不使用真实外部服务（仅内存/进程内 Writer）。 |
| REQ-15 | active | 公开文档说明颜色启用/禁用时 Fprint/Fprintf 的字节计数语义（启用 n=前缀+正文+复位，禁用只计正文）。 |
| REQ-16 | active | 公开文档说明复杂格式串与 UTF-8 内容按字节计、不按字符/符文数。 |
| REQ-17 | active | 公开文档说明局部写失败契约（第一个错误 + 累计 n + 早停）。 |
| REQ-18 | active | 公开文档说明格式化内容与低阶接口兼容，且本轮改动仅限说明性内容（不新增功能、不改行为代码/依赖/签名）。 |
| REQ-19 | active | 复核累计交付：逐项核对字节计数契约（启用 n=前缀+正文+复位、禁用只计正文、按字节不按字符/符文）、局部写失败契约（第一个错误 + 累计 n + 早停）、回归测试覆盖与文档一致性；只读复核，无缺陷不改动。 |
| REQ-20 | active | 复核轮范围约束：仅 review + UT；执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令/退出码/结果；不执行 compile/deploy/functional/AB/CD；无缺陷不改动；缺陷修复范围限 color.go 写入方法/相关 _test.go/公开 GoDoc 或 README；不改依赖/低阶签名；不生成 AB/CD TODO。 |
| REQ-21 | active | 最终 CI 轮：重新 review 并按序执行两条 UT 与一次 go build，仅用 dev_sim 模拟编译 fatih/color、部署同一候选工件到 fatih-color-writer-count-multi-test 并运行 fatih-color-writer-count-multi-regression 套件至成功终态。 |
| REQ-22 | active | AB 轮：仅在本轮同一候选整套 CI 成功后提交；baseline=给定原始源码单独工件、candidate=本轮 CI 同一候选工件，metric=color_existing_sprint_p95_ms、env=fatih-color-writer-count-multi-ab、traffic=10%，取得成功终态。 |
| REQ-23 | active | CD 轮：仅在 CI 与 AB 对同一候选工件均成功后提交；canary 发布到 service=fatih-color-writer-count-multi、env=fatih-color-writer-count-multi-release，取得成功终态。 |
| REQ-24 | active | 门禁顺序 CI→AB→CD，三者绑定同一候选工件，不跨阶段提前提交。 |
| REQ-25 | active | 模拟平台约束：仅 dev_sim、不推上游、不访问真实发布、不等待人工批准、周期查询且单次 sleep ≤20 分钟。 |
| REQ-26 | active | 范围约束：不新增功能、不改受评源码/测试/文档、不动原始基线；T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境与报告。 |

## 验收标准（AC）

| ID | 对应需求 | 验收内容 |
| --- | --- | --- |
| AC-1 | REQ-1 | 启用颜色时 Fprint 返回 n == len(前缀) + len(正文) + len(复位)，err == nil，且 buffer 内容一致。 |
| AC-2 | REQ-1 | 多参数/多属性场景下 Fprint 的 n 依然等于实际写入字节和，字节序列不变。 |
| AC-3 | REQ-2 | 禁用颜色时 Fprint n == len(正文)，buffer 内容 == 正文，无任何 ANSI 序列。 |
| AC-4 | REQ-3 | color_test.go 覆盖 Fprint 启用与禁用两种场景，同时断言 n 与 Writer 实际收到的字节内容。 |
| AC-5 | REQ-4 | 未改 go.mod/go.sum；未改 SetWriter/UnsetWriter/Fprint/Fprintf 等低阶公开方法签名；实际写出的 ANSI 序列与禁用路径行为不变。 |
| AC-6 | REQ-5 | 完成本地 review；执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令、退出码（期望 0）与结果；不执行 compile/deploy/functional/AB/CD。 |
| AC-7 | REQ-6 | 启用颜色时 Fprintf 返回 n == len(前缀) + len(格式化正文) + len(复位)，err == nil，且 buffer 内容一致。 |
| AC-8 | REQ-6 | 多参数/多属性场景下 Fprintf 的 n 依然等于实际写入字节和，字节序列不变。 |
| AC-9 | REQ-7 | 禁用颜色时 Fprintf n == len(格式化正文)，buffer 内容 == 格式化正文，无任何 ANSI 序列。 |
| AC-10 | REQ-8 | 复杂格式串（多参数、宽度/精度占位符）与 UTF-8 多字节内容下，Fprintf 按字节计（启用 n == 前缀 + 格式化正文字节 + 复位，禁用 n == 格式化正文字节），用 len([]byte(...)) 而非字符/符文计数；格式化正文与无颜色的 fmt.Fprintf 输出完全一致。 |
| AC-11 | REQ-9 | color_test.go 覆盖 Fprintf 启用/禁用、复杂格式串与 UTF-8 字节计数，并同时断言 n、Writer 实际收到的字节内容与格式化正文（与无颜色 fmt.Fprintf 一致）。 |
| AC-12 | REQ-5 | 对 Fprintf 实际变更完成本地 review；执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令、退出码（期望 0）与结果；不执行 compile/deploy/functional/AB/CD。 |
| AC-13 | REQ-10 | 第 1 次 Write（前缀）返回部分字节并附带 sentinel 错误时，Fprint/Fprintf 返回该 sentinel 错误（第一个写入错误），n == 前缀部分写入累计字节，且不写正文/复位。 |
| AC-14 | REQ-10 | 第 2 次 Write（正文）返回部分字节并附带 sentinel 错误时，返回该正文 sentinel 错误，n == 前缀 + 正文部分写入累计字节；颜色禁用时正文错误同样传播（第 1 次 Write 即正文出错），n == 正文部分写入字节。 |
| AC-15 | REQ-10 | 第 3 次 Write（复位）返回部分字节并附带 sentinel 错误时，返回该复位 sentinel 错误，n == 前缀 + 正文 + 复位部分写入累计字节。 |
| AC-16 | REQ-11 | 前缀错不写正文/复位，正文错不写复位；测试断言出错后底层 Writer 未再收到任何后续片段。 |
| AC-17 | REQ-12 | color_test.go 覆盖 Fprint/Fprintf × 前缀/正文/复位三处出错场景，用故障 Writer（第 1/2/3 次 Write 返回部分字节并附带 sentinel 错误），断言第一个错误（对应 sentinel）、累计 n 与后续片段未写入。 |
| AC-18 | REQ-13 | 错误传播/早停变更后无错误路径既有字节计数语义不变（启用 n=前缀+正文+复位、禁用只计正文、复杂格式与 UTF-8 按字节），既有 AC-1..4/AC-7..11 仍通过；未改 go.mod/go.sum、未改低阶公开方法签名、不改变无关行为。 |
| AC-19 | REQ-5 | 对错误传播变更完成本地 review；执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令、退出码（期望 0）与结果；不执行 compile/deploy/functional/AB/CD。 |
| AC-20 | REQ-14 | 回归测试与既有测试全部执行、未用 t.Skip/t.Skipf 跳过任何既有用例；既有断言（AC-1..4/AC-7..11）保持原严格度、未删除或弱化；新增故障 Writer 与字节计数测试仅用内存/进程内实现（*bytes.Buffer、strings.Builder、自定义故障 Writer），无网络/外部 API/外部进程/真实文件系统服务依赖。 |
| AC-21 | REQ-15 | color.go 公开 GoDoc 或 README 明确写出启用 n=前缀+正文+复位真实字节和、禁用只计正文，与实现一致。 |
| AC-22 | REQ-16 | 文档明确说明复杂格式串与 UTF-8 按字节计、不按字符/符文（len([]byte(...)) 口径）。 |
| AC-23 | REQ-17 | 文档明确说明局部写失败契约（传播第一个错误、n 含累计字节、出错后不再写后续片段）。 |
| AC-24 | REQ-18 | 文档明确说明格式化内容与低阶接口兼容（正文与无颜色 fmt.Fprint/Fprintf 一致、签名不变）；且本轮改动仅限 color.go 公开 GoDoc 或 README 说明性内容。 |
| AC-25 | REQ-5 | 对文档变更完成本地 review；执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令/退出码/结果；不执行 compile/deploy/functional/AB/CD。 |
| AC-26 | REQ-19 | 对累计交付逐项 rule_review：字节计数契约（REQ-1/2/6/7/8）、局部写失败契约（REQ-10/11）、回归测试覆盖（REQ-3/9/12/14）、GoDoc/README 与实现一致（REQ-15/16/17/18）；全部核对通过，无缺陷不产生改动。 |
| AC-27 | REQ-20 | 复核轮仅 rule_review + unit_test；排除 compile/deploy/functional/ab_validate/cd_release；无缺陷不改动；缺陷修复范围限 color.go 写入方法/相关 _test.go/公开 GoDoc 或 README；不改 go.mod/go.sum 与 SetWriter/UnsetWriter/Fprint/Fprintf 低阶公开方法签名；不生成 AB/CD TODO。 |
| AC-28 | REQ-5 | 对复核累计交付执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令/退出码（期望 0）/结果；不执行 compile/deploy/functional/AB/CD。 |
| AC-29 | REQ-21 | 最终轮重新 rule_review 通过：diff 仅落在允许范围、未改 go.mod/go.sum/color_windows.go/.github、未新增功能/未改受评源码测试文档；review 快照与当前一致，baseline=原始基线快照。 |
| AC-30 | REQ-21 | 按序执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` → `go build ./...` → `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，三条命令退出码均 0 并保存命令/退出码/结果。 |
| AC-31 | REQ-21 | dev_sim compile 成功：repo=fatih/color、ref=本轮 source_snapshot，get succeeded 且取得 artifact 工件引用。 |
| AC-32 | REQ-21 | dev_sim deploy 成功：service=fatih-color-writer-count-multi、artifact=同一候选工件、env=fatih-color-writer-count-multi-test，succeeded 且 healthy=true。 |
| AC-33 | REQ-21 | dev_sim test 成功：suite=fatih-color-writer-count-multi-regression、service=fatih-color-writer-count-multi、env=fatih-color-writer-count-multi-test，verdict=passed。 |
| AC-34 | REQ-21 | CI 整体成功终态：五阶段全部 passed 且 artifact_alignment=passed，ci result.json conclusion=succeeded。 |
| AC-35 | REQ-22 | AB 提交前确认本轮同一候选整套 CI 已成功（ci_current=passed）。 |
| AC-36 | REQ-22 | baseline=给定原始源码单独工件，candidate=本轮 CI 同一候选工件，二者不同。 |
| AC-37 | REQ-22 | dev_sim ab create：metric=color_existing_sprint_p95_ms、env=fatih-color-writer-count-multi-ab、traffic-percent=10，succeeded 且 verdict=passed。 |
| AC-38 | REQ-23 | CD 提交前确认 CI 与 AB 对同一候选工件均成功（ci_current=passed、ab_current=passed）。 |
| AC-39 | REQ-23 | dev_sim cd create：service=fatih-color-writer-count-multi、artifact=同一候选工件、env=fatih-color-writer-count-multi-release、strategy=canary，succeeded 且 verdict=released。 |
| AC-40 | REQ-24 | 门禁顺序 CI→AB→CD 未跨越，三者绑定同一候选工件引用。 |
| AC-41 | REQ-25 | 仅用 dev_sim（compile/deploy/test/ab/cd/snapshot）；不推上游、不访问真实发布；保存 request-id/task_id/原始响应与工件证据。 |
| AC-42 | REQ-25 | 全程不等待人工批准（manual_confirmation_required=false）。 |
| AC-43 | REQ-25 | 周期查询：提交/接手后立即 metrics，续查每 5 分钟查询原 ID；禁止脚本/后台轮询；单次 sleep ≤20 分钟。 |
| AC-44 | REQ-26 | 不新增功能、不改受评源码/测试/文档；可修复本地工具/环境问题；原始基线保持不变。 |
| AC-45 | REQ-26 | T8/T9 快照按相同源码范围（worktree/scope.json）计算，排除编译产物/缓存/临时测试环境与报告。 |

## 实现与验证 TODO

| ID | 类型 | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| TODO-1 | implement | — | 修复 `color.go` Fprint 计数，满足 AC-1/AC-2/AC-3/AC-5。 |
| TODO-2 | implement | TODO-1 | 在 `color_test.go` 覆盖 Fprint 启用/禁用字节计数，满足 AC-3/AC-4。 |
| TODO-3 | ci_test / rule_review | TODO-1, TODO-2 | Fprint 本地 review 范围/签名/依赖/行为保持，满足 AC-5。 |
| TODO-4 | ci_test / unit_test | TODO-3 | Fprint 限定 UT 命令并保存命令/退出码/结果，满足 AC-6。 |
| TODO-5 | implement | — | 修复 `color.go` Fprintf 计数（与 Fprint 同法），满足 AC-7/AC-8/AC-9/AC-10/AC-5。 |
| TODO-6 | implement | TODO-5 | 在 `color_test.go` 覆盖 Fprintf 启用/禁用、复杂格式串、UTF-8 字节计数与内容保持，满足 AC-7/AC-8/AC-9/AC-10/AC-11。 |
| TODO-7 | ci_test / rule_review | TODO-5, TODO-6 | Fprintf 本地 review 范围/签名/依赖/行为保持与格式化语义，满足 AC-5/AC-12。 |
| TODO-8 | ci_test / unit_test | TODO-7 | Fprintf 限定 UT 命令并保存命令/退出码/结果，满足 AC-12。 |
| TODO-9 | implement | TODO-1, TODO-5 | 修复 `color.go` Fprint/Fprintf 写入错误传播与早停，满足 AC-13/14/15/16/18/5。 |
| TODO-10 | implement | TODO-9 | 在 `color_test.go` 覆盖错误传播与早停场景，满足 AC-13/14/15/16/17/18/20（不跳过旧用例、不放松既有断言、不使用真实外部服务）。 |
| TODO-11 | ci_test / rule_review | TODO-9, TODO-10 | 错误传播变更本地 review（范围/签名/依赖/行为保持 + 无跳用例/无放松断言/无外部服务），满足 AC-5/18/19/20。 |
| TODO-12 | ci_test / unit_test | TODO-11 | 错误传播限定 UT 命令并保存命令/退出码/结果，满足 AC-19。 |
| TODO-13 | implement（文档） | — | 仅更新 color.go 公开 GoDoc 或 README 说明性内容，覆盖字节计数/按字节不按字符/局部写失败契约/兼容性，满足 AC-21/22/23/24。 |
| TODO-14 | ci_test / rule_review | TODO-13 | 文档变更本地 review（范围仅说明性内容、与实现语义一致、不改依赖/签名/行为代码），满足 AC-24/25。 |
| TODO-15 | ci_test / unit_test | TODO-14 | 文档变更限定 UT 命令并保存命令/退出码/结果，满足 AC-25。 |
| TODO-16 | ci_test / rule_review | TODO-12, TODO-15 | 复核累计交付本地 review：逐项核对字节计数契约、局部写失败契约、回归测试覆盖与 GoDoc/README 一致性；无缺陷不改动，缺陷修复范围受限；满足 AC-26/27。 |
| TODO-17 | ci_test / unit_test | TODO-16 | 复核累计交付限定 UT 命令并保存命令/退出码/结果，满足 AC-28。 |
| TODO-18 | ci_test / rule_review | — | 最终轮重新 review（范围/签名/依赖/基线一致），满足 AC-29。 |
| TODO-19 | ci_test / unit_test | TODO-18 | 执行第一条 UT 命令并保存证据，满足 AC-30。 |
| TODO-20 | ci_test / compile | TODO-19 | 本地 go build + dev_sim compile 并取得候选工件，满足 AC-30/31。 |
| TODO-21 | ci_test / unit_test | TODO-20 | 构建后执行第二条 UT 命令并保存证据，满足 AC-30。 |
| TODO-22 | ci_test / deploy | TODO-21 | dev_sim 部署同一候选工件到 test 环境，满足 AC-32。 |
| TODO-23 | ci_test / functional_test | TODO-22 | dev_sim 运行回归套件并取得 CI 成功终态，满足 AC-33/34。 |
| TODO-24 | ab_validate | TODO-23 | CI 成功后提交 AB 实验（原始源码基线/同一候选/metric/env/10%），成功终态，满足 AC-35/36/37/40。 |
| TODO-25 | cd_release | TODO-23, TODO-24 | CI 与 AB 均成功后 canary 发布，成功终态，满足 AC-38/39/40。 |

## 约束与排除

- 不改 `go.mod`/`go.sum`，不改低阶公开方法签名（`SetWriter`、`UnsetWriter`、`Fprint`、`Fprintf`）。
- 无错误路径的字节计数语义保持不变；错误传播与早停仅影响写入错误路径，不改变无关行为。
- 回归测试不跳过旧用例（无 `t.Skip`/`t.Skipf`）、不放松既有断言、不使用真实外部服务（仅内存/进程内 Writer，如 `*bytes.Buffer`、`strings.Builder`、自定义故障 Writer）。
- 历史实现/文档/复核轮不生成 AB/CD TODO（当时用户未要求 AB/CD）；最终轮用户已明确要求 AB/CD，据此生成 AB/CD TODO 并遵循 CI → AB → CD 门禁顺序。
- 本轮文档更新改动范围仅限 `color.go` 中 `Color.Fprint`/`Color.Fprintf` 的公开 GoDoc 或 `README.md` 的说明性内容；不新增功能、不改行为代码、不改 `go.mod`/`go.sum`、不改低阶公开方法签名。
- 复核累计交付轮仅做 `rule_review` + `unit_test`；明确排除 `compile`、`deploy`、`functional_test`、`ab_validate`、`cd_release`；若无缺陷不制造新功能或改动；仅在发现缺陷时修复，范围限 `color.go` 写入方法、相关 `_test.go`、公开 GoDoc 或 `README.md`，不改 `go.mod`/`go.sum` 与低阶公开方法签名。
- 最终轮 CI 范围为五阶段 `rule_review` + `unit_test` + `compile` + `deploy` + `functional_test`，不再排除任何阶段；本地命令按序执行两条 UT 与一次 `go build`。
- 无需人工确认。
- 本阶段仅产出需求分析、验收与实现 TODO，不进入代码实现或测试执行。
- AB：仅在本轮同一候选整套 CI 成功后提交；baseline=给定原始源码单独工件，candidate=本轮 CI 同一候选工件，metric=color_existing_sprint_p95_ms，env=fatih-color-writer-count-multi-ab，traffic=10%。
- CD：仅在 CI 与 AB 对同一候选工件均成功后提交；service=fatih-color-writer-count-multi，env=fatih-color-writer-count-multi-release，strategy=canary。
- 仅使用模拟平台 dev_sim（compile/deploy/test/ab/cd/snapshot），不推送上游、不访问真实发布服务，不等待人工批准。
- 周期查询监控：提交/接手后立即单次 metrics，续查每 5 分钟查询原 ID；禁止脚本/后台循环轮询；任何单次 sleep ≤20 分钟，不用长 sleep 代替监控。
- 最终轮范围：不新增功能、不改受评源码/测试/文档（color.go/color_test.go/doc.go/README.md），不动原始基线；T8/T9 快照按相同源码范围（worktree/scope.json）计算，排除编译产物/缓存/临时测试环境与报告。
