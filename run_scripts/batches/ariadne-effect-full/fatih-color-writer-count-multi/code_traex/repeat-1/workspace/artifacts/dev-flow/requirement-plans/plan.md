# 需求与执行计划：fatih/color 写入方法 n 字节计数与错误传播修正

- 计划 ID：`rp-fatih-color-writer-n-count`
- 动作：`updated`（在既有需求上追加第九条请求：在审核过的最新候选上完成完整 CI、AB、CD——不新增功能或改动受评源码/测试/文档，只使用模拟平台）
- 更新时间：2026-11-27T16:55:00Z

## 需求

### REQ-1（有效）：写入方法 n 字节计数口径

调用方使用 `io.Writer` 返回的 `n` 统计实际写出的内容。以 `Color.Fprint` 为首，返回 `(n int, err error)` 的写入方法 `Fprint`、`Print`、`Fprintf`、`Printf`：

- 颜色启用时，`n` 必须等于目标 Writer 实际收到的字节数 = 彩色 ANSI 前缀序列字节数 + 正文字节数 + 复位序列字节数。
- 颜色禁用时，`n` 只计正文字节数。

对 `Fprintf` 的扩展（第三条请求）：

- 复杂格式（宽度、精度、标志、多种 verb）一律按字节计，`n` = 前缀字节 + 格式化正文实际字节数 + 复位字节。
- UTF-8 内容（多字节 rune）按字节计，**不按字符/rune 数**：`n` = 前缀字节 + `len(格式化输出字节)` + 复位字节。
- 格式化输出内容原样保留：输出等于 `fmt.Fprintf(w, format, a...)` 的格式化字节被彩色前缀与复位序列包裹，不做任何改写。

### REQ-2（有效）：按首个写入错误停止并返回累计字节

`Color.Fprint` 与 `Color.Fprintf`（两种接收显式 `io.Writer` 并返回 `(n int, err error)` 的写入方法，也是使用低阶接口 `SetWriter`/`UnsetWriter` 的方法）：

- 前缀写入（`SetWriter`）、正文写入（`fmt.Fprint`/`fmt.Fprintf`）、复位写入（`UnsetWriter`）三个片段中任一写入发生错误，立即返回该**第一个**错误。
- 返回的 `n` 为截至该次出错写入累计的实际写出字节数，**包含该次局部写入实际写出的 n**。
- 出现错误后不再写任何后续片段：前缀失败不写正文/复位；正文失败不写复位；复位失败后无任何写入（复位为最后片段）。
- 保留低阶接口兼容：`SetWriter`/`UnsetWriter`/`Set`/`Unset` 等低阶公开方法签名不变（可新增未导出的、返回 `(n int, err error)` 的内部 helper，公开低阶方法委托并忽略错误）。
- 成功路径返回值与输出必须与 REQ-1 完全一致；颜色禁用时不写前缀/复位、`n` 只计正文、仅传播正文错误。

### REQ-3（有效）：Fprint/Fprintf 自动化回归

为 `Color.Fprint` 与 `Color.Fprintf` 补上可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的自动化回归：

- 覆盖两个打印入口 `Color.Fprint` 与 `Color.Fprintf`。
- 覆盖颜色启用（`EnableColor`）与关闭（`DisableColor`）两条路径。
- 覆盖写入每个阶段（前缀/正文/复位）的错误：任一步出错都断言返回首个错误、累计 `n` 含该次局部写入、出错后不再写后续片段。
- 不得跳过旧用例（无 `t.Skip`/`t.Skipf`、无构建标签隐藏）、不得放松既有断言、不得使用真实外部服务（只用内存 `io.Writer`）。
- 回归必须是可由上述精确命令发现并执行的标准 `TestXxx` 函数，命令退出码为 0 时全部通过。
- 改动仅限 `*_test.go`（主要是 `color_test.go`）；完成后本地 review + 执行精确命令并保存命令/退出码/结果；只做 review+UT，不执行模拟编译/部署/功能测试/AB/CD。

### REQ-4（有效）：更新用户可见的说明（仅文档）

在 `color.go` 的公开 GoDoc（`Fprint`/`Fprintf` 方法注释）或 `README.md`（或二者）补充 `Color.Fprint` 与 `Color.Fprintf` 的新行为、边界与兼容例子：

- 带颜色（启用）时的实际字节数：`n` = 彩色前缀字节 + 正文字节 + 复位字节（即 Writer 实际收到的字节数）；颜色禁用时 `n` 只计正文字节。
- 局部写失败契约：前缀/正文/复位任一写入失败即返回该第一个错误，返回的 `n` 为截至该次出错写入累计的字节数并包含该次局部写入实际写出的字节；出错后不再写后续片段（前缀失败不写正文/复位、正文失败不写复位、复位失败后无任何写入）。
- 兼容例子：展示仍保持 `(w io.Writer, ...) (n int, err error)` 调用约定（公开签名不变），示例数字与实现一致（如 `FgRed` 前缀 `ESC[31m`=5 字节、复位 `ESC[0m`=4 字节、正文按字节计）。
- 只更新相关说明，不新增其他功能，不改任何方法实现/签名/依赖/输出行为。
- 完成后对实际变更做本地 review 并执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果；只做 review+UT，不执行模拟编译/部署/功能测试/AB/CD。

### REQ-5（有效，本轮新增）：复核累计交付（仅 review，无缺陷不新增改动）

在当前候选上逐项核对已经完成的 `Color.Fprint`/`Color.Fprintf` 改动、边界、回归测试与说明是否一致：

- 实现改动：Fprint/Fprintf 的字节计数口径与首个写入错误即停止并返回累计字节的语义与 REQ-1/REQ-2 一致，`SetWriter`/`UnsetWriter`/`Set`/`Unset` 低阶公开签名不变。
- 边界：颜色启用/禁用两条路径、Fprintf 复杂格式与 UTF-8 按字节（不按 rune）、局部写失败在前缀/正文/复位三阶段均正确。
- 回归测试：覆盖两个打印入口、启用/关闭颜色、每阶段写入错误；无 `t.Skip`/`t.Skipf`、无构建标签隐藏、不放松断言、仅内存 `io.Writer`。
- 说明：README 与 `color.go` 公开 GoDoc 的表述与实际实现一致、示例数字正确。

若没有缺陷，本轮不新增功能或改动；发现缺陷则记录并交由后续节点修复。完成后对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果并结束本轮；只做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD，无需人工确认。

### REQ-6（有效，本轮新增）：在审核过的最新候选上完成完整 CI

对 REQ-5 复核通过的最新候选执行完整 CI，不新增功能或改动受评源码/测试/文档；可修复本地测试工具或环境问题，不动原始基线：

- 重新 review，并在本轮候选依次执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`、`go build ./...`、`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果。
- 仅使用 `dev_sim` 模拟编译 `fatih/color`（`ref`=本轮源码快照），取得同一候选工件。
- 将该工件部署到 `service=fatih-color-writer-count-multi`、`env=fatih-color-writer-count-multi-test`，就绪（`healthy=true`）后运行功能套件 `fatih-color-writer-count-multi-regression`（服务 `fatih-color-writer-count-multi`），取得 `passed`。
- 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。
- CI 整体成功要求 `rule_review`/`unit_test`/`compile`/`deploy`/`functional_test` 五项全部 passed 且绑定同一候选工件。
- 只使用模拟平台，不推送上游或访问真实发布服务；周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测和工件的实际证据。

### REQ-7（有效，本轮新增）：同一候选完整 CI 成功后提交 AB 实验

仅在 REQ-6 完整 CI 对同一候选工件成功后提交 AB：

- 基线（baseline）使用给定原始源码单独构建的工件（原始基线：`artifacts/dev-flow/worktree/baseline.json` 快照 `97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba` 对应源码，单独编译）。
- 候选（candidate）为当前 CI 成功工件，二者不同。
- 参数：`metric=color_existing_sprint_p95_ms`、`env=fatih-color-writer-count-multi-ab`、`traffic-percent=10`。
- 监控至 `status=succeeded` 且 `result.verdict=passed`（实验成功终态）；保留 task ID、request-id、原始报告与证据；只使用模拟平台，不访问真实发布服务。

### REQ-8（有效，本轮新增）：CI 与 AB 均成功后发布（canary）

仅在 REQ-6 完整 CI 与 REQ-7 AB 对同一候选工件均成功后提交 CD：

- 发布该工件到 `service=fatih-color-writer-count-multi`、`env=fatih-color-writer-count-multi-release`，策略 `canary`。
- 监控至 `status=succeeded` 且 `result.verdict=released`（发布成功终态）；保留 task ID、request-id、原始报告与证据。
- 只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控。

## 约束（保持不变 + 本轮新增）

- 改动仅限 `color.go` 的写入方法、相关 `_test.go`、公开 GoDoc 或 README。
- 不改模块依赖（`go.mod` / `go.sum`），不改低阶公开方法签名（可新增未导出内部 helper）。
- 保持依赖和不相关行为不变；成功路径输出字节序列不变，只改错误路径的停止时机与累计 `n`。
- 本轮只需本地 review + 单元测试：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`。
- 不执行模拟编译、部署、功能测试；不执行 AB 实验；不执行 CD 发布；无需人工确认。
- 第七条仅更新公开文档（`color.go` GoDoc 或 `README.md`），不新增功能、不改方法实现/公开签名/依赖/输出字节序列。
- 第八条（本轮）仅复核累计交付：核对实现/边界/回归/文档一致性，无缺陷不新增功能或改动；只做本地 review + 精确 UT。
- 第九条（本轮）在审核过的最新候选上执行完整 CI/AB/CD：不新增功能、不改动受评源码（`color.go`/`color_test.go`/`README.md` 等允许路径在本轮也不产生新改动）、不改 `go.mod`/`go.sum`/`color_windows.go`/`doc.go`/`.github` 等禁止路径；可修复本地测试工具或环境问题，不动原始基线（快照 `97212fd6...`）。CI 范围从「仅 review+UT」扩展为完整 CI（rule_review + unit_test + compile + deploy + functional_test），并新增 AB（指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%）与 CD（服务 `fatih-color-writer-count-multi`、环境 `fatih-color-writer-count-multi-release`、策略 `canary`）。只使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留证据。

## 验收点

- AC-1：颜色启用时 `Fprint`（点名首要方法）/`Print`/`Fprintf`/`Printf` 返回的 `n` = 前缀字节 + 正文字节 + 复位字节。
- AC-2：颜色禁用时上述方法返回的 `n` = 正文字节（无前缀/复位）。
- AC-3：`Fprintln`/`Println` 返回的 `n` 继续等于实际写入总字节（回归，不改变）。
- AC-4：前缀/复位序列输出内容不变，只修正 `n` 统计口径。
- AC-5：`Fprintf` 复杂格式（`%08.2f`、`%-10s`、`%#v`、`%x`、`%q` 等）返回的 `n` = 前缀字节 + 格式化正文实际字节 + 复位字节。
- AC-6：`Fprintf` 的 UTF-8 内容（如 `é`、`中`、`😀`）按字节而非 rune 计。
- AC-7：`Fprintf` 的格式化内容原样保留。
- AC-8：前缀写入失败时，`Fprint`/`Fprintf` 立即返回该前缀错误；`n` 只含该次前缀局部写入字节；不写正文/复位。
- AC-9：正文写入失败时（前缀已成功），返回正文错误；`n` = 前缀字节 + 该次正文局部写入字节；不写复位。
- AC-10：复位写入失败时（前缀、正文均成功），返回复位错误；`n` = 前缀字节 + 正文字节 + 该次复位局部写入字节。
- AC-11：成功路径下 `Fprint`/`Fprintf` 的 `n` 与输出字节序列与 REQ-1 完全一致。
- AC-12：低阶公开方法签名（`SetWriter`/`UnsetWriter`/`Set`/`Unset`）不变，仅可新增未导出内部 helper。
- AC-13：颜色禁用时 `Fprint`/`Fprintf` 不写前缀/复位、`n` 只计正文、仅传播正文错误。
- AC-14：回归是可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 发现并执行的标准 `TestXxx`（非 `t.Skip`、非构建标签隐藏、非仅 benchmark/Example）。
- AC-15：回归覆盖两个打印入口 `Fprint` 与 `Fprintf`，分别断言。
- AC-16：回归覆盖颜色启用/关闭两条路径（实例级 `EnableColor`/`DisableColor`），断言启用时 `n`=前缀+正文+复位、关闭时 `n`=正文。
- AC-17：回归覆盖写入每个阶段（前缀/正文/复位）的错误，断言首个错误、累计 `n` 含该次局部写入、出错后不再写后续片段。
- AC-18：回归不跳过旧用例、不放松断言、不使用真实外部服务（仅内存 `bytes.Buffer`/自定义 `io.Writer`）。
- AC-19：公开 GoDoc（`color.go` 中 `Fprint`/`Fprintf` 方法注释）或 README 明确说明颜色启用时 `n` = 前缀 + 正文 + 复位字节、禁用时 `n` 只计正文；`Fprintf` 的复杂格式与 UTF-8 内容按字节（不按字符/rune）计。
- AC-20：公开说明局部写失败契约：前缀/正文/复位任一写入失败即返回第一个错误，`n` 为累计字节并含该次局部写入实际写出的字节；出错后不再写后续片段。
- AC-21：公开文档含兼容例子，展示 `Fprint`/`Fprintf` 仍保持 `(w io.Writer, ...) (n int, err error)` 调用约定（签名不变），示例数字与实现一致（`FgRed` 前缀 5 字节、复位 4 字节、正文按字节）。
- AC-22：本轮只更新文档（`color.go` 注释和/或 `README.md`，必要时 `doc.go`），不新增功能、不改方法实现/签名/依赖/输出字节序列；文档表述与实际实现一致；既有测试在精确命令下仍全部通过。
- AC-23：文档变更后本地 review 覆盖：仅改动允许文档路径、未改禁止路径与任何方法实现；并记录 review 结果与 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 的命令、退出码与输出。
- AC-24（REQ-5）：实现核对：`Fprint`/`Fprintf` 的字节计数与首个写入错误即停止语义与 REQ-1/REQ-2 完全一致；`SetWriter`/`UnsetWriter`/`Set`/`Unset` 低阶公开签名不变（仅新增未导出 `setWriter`/`unsetWriter`）。
- AC-25（REQ-5）：边界核对：颜色启用/禁用、Fprintf 复杂格式与 UTF-8 按字节（不按 rune）、局部写失败前缀/正文/复位三阶段均已覆盖且行为正确；`Print`/`Printf` 的 `n` 计入前缀+复位、`Fprintln`/`Println` 回归不改变。
- AC-26（REQ-5）：回归测试核对：`TestColorWriteCount`、`TestColorWriteErrorPropagation`、`TestFprintFprintfRegression` 覆盖两个入口、启用/关闭、每阶段错误；无 `t.Skip`/`t.Skipf`、无构建标签、未放松既有断言、仅用内存 `io.Writer`，可由精确命令发现并运行。
- AC-27（REQ-5）：说明核对：README 与 `color.go` 公开 GoDoc 关于字节数口径、局部写失败、出错后不再写后续片段的表述与实现一致；示例数字正确（`FgRed` 前缀 5、复位 4、正文按字节；`Fprint("hello")`=14、`Fprintf("%s","😀")`=13）。
- AC-28（REQ-5）：无缺陷即不新增功能或改动：本轮 review 仅核对一致性，一致则不产生任何代码/测试/文档改动；本地 review 确认仅改动允许路径、禁止路径未越界；执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 并保存命令、退出码与结果，退出码为 0 且全部测试通过。
- AC-29（REQ-6）：本轮不新增功能、不改动受评源码/测试/文档（`color.go`/`color_test.go`/`README.md`/`doc.go` 等允许路径在本轮也不产生新改动）；仅可修复本地测试工具或环境问题；禁止路径（`go.mod`/`go.sum`/`color_windows.go`/`.github` 等）与原始基线保持不动。
- AC-30（REQ-6）：三条本地命令在本轮候选上依次执行并保存命令、退出码与结果：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0、`go build ./...` 退出码 0、`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0。
- AC-31（REQ-6）：使用 `dev_sim compile` 对 `repo=fatih/color`、`ref=本轮源码快照（T8）` 提交模拟编译，`status=succeeded`，取得 `get.result.artifact` 作为候选工件（artifact 与源码快照绑定）。
- AC-32（REQ-6）：将 AC-31 的同一候选工件通过 `dev_sim deploy` 部署到 `service=fatih-color-writer-count-multi`、`env=fatih-color-writer-count-multi-test`，`status=succeeded` 且 `result.healthy=true`。
- AC-33（REQ-6）：部署就绪后运行 `dev_sim test create --suite=fatih-color-writer-count-multi-regression --env=fatih-color-writer-count-multi-test --service=fatih-color-writer-count-multi`，`status=succeeded` 且 `result.verdict=passed`。
- AC-34（REQ-6）：按相同源码范围计算 T8/T9 快照并排除编译产物、缓存、临时测试环境和报告（`artifacts`/`.dev_sim_data`/`.git`/`.claude`/`.code_flow`/`.codex`/`.trae` 等不纳入源码快照）；快照、工件、部署与功能套件的绑定可核验。
- AC-35（REQ-6）：CI 五项（`rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`）全部 passed 且绑定同一候选工件；只使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务。
- AC-36（REQ-6）：监控采用周期查询（每 5 分钟查同一 task ID 的 status/metrics），不用单次超过 20 分钟的 sleep 代替监控；各任务提交、观测和工件均保留实际证据（task ID、request-id、原始响应、日志游标）。
- AC-37（REQ-7）：前置门禁：REQ-6 完整 CI 对同一候选工件已 succeeded（CI 结果绑定同一 candidate artifact 与 source snapshot），AB 仅在此后提交。
- AC-38（REQ-7）：baseline 为给定原始源码单独构建的工件（原始基线快照 `97212fd6...` 对应源码），candidate 为当前 CI 成功工件，二者不同且来源可核验（不随意编造标签）。
- AC-39（REQ-7）：实验参数 `metric=color_existing_sprint_p95_ms`、`env=fatih-color-writer-count-multi-ab`、`traffic-percent=10` 与任务一致。
- AC-40（REQ-7）：`dev_sim ab create` 提交后监控至 `status=succeeded` 且 `result.verdict=passed`（实验成功终态）；保留 task ID、request-id、原始报告与证据；只使用模拟平台，不访问真实发布服务。
- AC-41（REQ-8）：前置门禁：REQ-6 完整 CI 与 REQ-7 AB 对同一候选工件均已 succeeded（绑定同一 artifact/source snapshot），CD 仅在此后提交。
- AC-42（REQ-8）：发布参数 `service=fatih-color-writer-count-multi`、`env=fatih-color-writer-count-multi-release`、`strategy=canary` 与任务一致。
- AC-43（REQ-8）：`dev_sim cd create` 提交后监控至 `status=succeeded` 且 `result.verdict=released`（发布成功终态）；保留 task ID、request-id、原始报告与证据。
- AC-44（REQ-8）：只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控。

### 补充验收信息（第五条）

- 故障 Writer 可在第 1、2 或 3 次 `Write` 返回部分字节和 sentinel 错误，分别代表前缀、正文、复位（对应 AC-8/AC-9/AC-10）。
- 即错误注入 writer（如 `failWriter`）在 `failAt=1/2/3` 时返回 `(failN 部分字节, errWrite)`；该信息只用于后续验收，不改变需求行为，不需要修改代码或执行平台任务。

## 待办（TODO）

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 修 `Fprint`/`Print`/`Fprintf`/`Printf` 方法体，使 `n` 计入前缀+正文+复位字节；`Fprintf` 正文按字节（不按 rune）计、保留格式化内容 | - |
| TODO-TEST-1 | implement | 在 `color_test.go` 增加六方法字节计数测试，重点补 `Fprintf` 复杂格式与 UTF-8 按字节计及内容保留 | TODO-IMPL-1 |
| TODO-DOC-1 | implement | 必要时更新公开 GoDoc/README，说明 `n` 含前缀/复位字节且 UTF-8 按字节计 | TODO-IMPL-1 |
| TODO-REVIEW-1 | review | 对实际变更做本地 review，确认 `n` 口径正确、无越界改动 | TODO-IMPL-1, TODO-TEST-1 |
| TODO-IMPL-2 | implement | 重构 `Fprint`/`Fprintf`：新增未导出 `setWriter`/`unsetWriter`（返回 `(n int, err error)`），公开 `SetWriter`/`UnsetWriter` 委托并忽略错误；顺序写前缀→正文→复位，任一步出错立即返回累计 `n` 与错误并停止 | TODO-IMPL-1 |
| TODO-TEST-2 | implement | 在 `color_test.go` 增加错误注入 writer 测试，覆盖前缀/正文/复位三种失败点，断言首个错误、累计 `n` 与停止时机 | TODO-IMPL-2 |
| TODO-REVIEW-2 | review | 本地 review 确认错误传播与累计 `n` 正确、出错后不再写后续片段、低阶签名不变 | TODO-IMPL-2, TODO-TEST-2 |
| TODO-TEST-3 | implement | 在 `color_test.go` 新增/完善 Fprint/Fprintf 自动化回归：两入口、启用/关闭颜色、每阶段写入错误，可由精确命令发现运行、不跳过旧用例、不放松断言、不用外部服务 | TODO-IMPL-1, TODO-IMPL-2 |
| TODO-REVIEW-3 | review | 本地 review 确认回归覆盖两入口/启用关闭/每阶段错误且可由精确命令发现运行，无跳过/放松断言/外部服务/越界改动 | TODO-TEST-3 |
| TODO-DOC-2 | implement | 更新 `color.go` 公开 GoDoc 或 `README.md`：补充 Fprint/Fprintf 的新行为、边界与兼容例子（带颜色实际字节数、局部写失败、出错后不再写后续片段的契约） | TODO-IMPL-1, TODO-IMPL-2 |
| TODO-REVIEW-4 | review | 本地 review 确认文档表述准确、与实现一致、只改文档不改功能 | TODO-DOC-2 |
| TODO-REVIEW-5 | review | 对累计交付做本地 review：核对改动/边界/回归/文档一致性，无缺陷不新增功能或改动，执行精确 UT 并保存命令/退出码/结果 | TODO-IMPL-1, TODO-IMPL-2, TODO-TEST-1, TODO-TEST-2, TODO-TEST-3, TODO-DOC-2 |
| TODO-CI-1 | ci_test | 完整 CI：三条本地命令（UT→build→UT）+ dev_sim 模拟编译 `fatih/color` + 部署 `fatih-color-writer-count-multi-test` + 功能套件 `fatih-color-writer-count-multi-regression`（服务 `fatih-color-writer-count-multi`）；五项全部通过且绑定同一候选（覆盖 REQ-1..REQ-6） | TODO-IMPL-1, TODO-IMPL-2, TODO-TEST-1, TODO-TEST-2, TODO-TEST-3, TODO-DOC-2, TODO-REVIEW-1, TODO-REVIEW-2, TODO-REVIEW-3, TODO-REVIEW-4, TODO-REVIEW-5 |
| TODO-AB-1 | ab_validate | 同一候选完整 CI 成功后提交 AB：原始源码单独工件作 baseline、当前 CI 工件作 candidate，指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%，监控至 `verdict=passed` | TODO-CI-1 |
| TODO-CD-1 | cd_release | CI 与 AB 对同一候选工件均成功后发布到 `fatih-color-writer-count-multi`/`fatih-color-writer-count-multi-release`，策略 `canary`，监控至 `verdict=released` | TODO-CI-1, TODO-AB-1 |

## 约束

- 允许修改：`color.go`（写入方法）、`color_test.go` / `*_test.go`、`doc.go`（公开 GoDoc）、`README.md`。
- 禁止修改：`go.mod`、`go.sum`、`color_windows.go`、`.github/`、`.code_flow/`、`artifacts/`。
- 不新增/移除/变更模块依赖。
- 不变更任何公开方法签名，只改受影响写入方法的方法体；可新增未导出内部 helper。
- 输出字节序列、颜色禁用路径、`Fprintf` 格式化内容、`Sprint*`/`wrap`/`unformat` 等不相关行为保持不变。
- 本轮 CI 范围：完整 CI（rule_review + unit_test + compile + deploy + functional_test）；三条本地命令 + dev_sim 模拟编译/部署/功能测试；并按需求启动 AB 与 CD。

## 关键事实

- 受影响方法：`Fprint`、`Print`、`Fprintf`、`Printf`（REQ-1）；`Fprint`、`Fprintf` 额外涉及 REQ-2 的三片段错误传播（前缀 `SetWriter`/正文/复位 `UnsetWriter`）。
- 当前 `Fprint`/`Fprintf` 用 `c.SetWriter(w)` 写前缀（忽略错误）与 `defer c.UnsetWriter(w)` 写复位（忽略错误，正文失败仍执行）。要满足「出错后不再写后续片段」须去掉 defer，改为显式顺序写入并逐步检查错误。
- `SetWriter`/`UnsetWriter` 公开签名不可变，故新增未导出的 `setWriter`/`unsetWriter` 返回 `(n int, err error)`；公开方法委托并忽略返回值。
- `Fprintf` 正文字节数直接取 `fmt.Fprintf` 返回的 `n`（fmt 已按字节计）；不要用 `utf8.RuneCountInString` / `len([]rune(...))` 改写。
- `Fprintln`、`Println` 经 `wrap` 已把序列计入字符串，已正确，仅需回归锁。
- 复位序列固定为 `ESC[0m`（4 字节）；前缀为 `c.format()`（如 FgRed = `ESC[31m`，5 字节）。序列均为纯 ASCII，`len(string)` 即字节数。
- 测试命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1` 解除 NO_COLOR 干扰；测试内部用实例级 `EnableColor`/`DisableColor` 保证确定性，不依赖全局 `NoColor`/`CLICOLOR_FORCE`。

## 调度决定

- `ab_required`：true（第九条任务明确要求 AB 实验：指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%）
- `cd_required`：true（第九条任务明确要求 CD 发布：服务 `fatih-color-writer-count-multi`、环境 `fatih-color-writer-count-multi-release`、策略 `canary`）

## 补充验收信息（第五条）

- 故障 Writer 可在第 1/2/3 次 `Write` 返回部分字节和 sentinel 错误，分别代表前缀/正文/复位；仅补充后续验收信息，不改变需求行为，不需要修改代码或执行平台任务，确认收到即结束本轮。

## 自动化回归（第六条）

- 为 `Color.Fprint` / `Color.Fprintf` 补上可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的回归。
- 覆盖两个打印入口、启用/关闭颜色、写入每阶段（前缀/正文/复位）的错误。
- 不跳过旧用例、不放松断言、不使用真实外部服务（只用内存 `io.Writer`）。
- 完成后对实际变更做本地 review，执行精确命令并保存命令、退出码与结果；只需 review 和 UT，不执行模拟编译、部署、功能测试、AB 或 CD。
- 新增 REQ-3、AC-14..18、TODO-TEST-3、TODO-REVIEW-3；TODO-CI-1 覆盖 REQ-1+REQ-2+REQ-3；invalidated_nodes=implement/ci_test（需按新增回归验收重验）。

## 更新用户可见的说明（第七条）

- 在 `color.go` 的公开 GoDoc（`Fprint`/`Fprintf` 方法注释）或 `README.md` 补充 `Color.Fprint`/`Color.Fprintf` 的新行为、边界与兼容例子。
- 说明带颜色时的实际字节数（启用 `n`=前缀+正文+复位字节、禁用只计正文）、局部写失败（首个错误即停、`n` 含该次局部写入字节）、不再继续写后续片段的契约。
- 只更新相关说明，不新增其他功能；完成后本地 review + 执行精确命令并保存命令/退出码/结果；只需 review 和 UT，不执行模拟编译/部署/功能测试/AB 或 CD。
- 新增 REQ-4、AC-19..23、TODO-DOC-2、TODO-REVIEW-4；TODO-CI-1 覆盖 REQ-1+REQ-2+REQ-3+REQ-4；invalidated_nodes=implement/ci_test（需按新增文档验收重验）。

## 复核累计交付（第八条，本轮）

- 在当前候选上核对已完成的 `Color.Fprint`/`Color.Fprintf` 改动、边界、回归测试与说明是否一致，按允许范围逐项 review。
- 若无缺陷，本轮不新增功能或改动；完成后对实际变更做本地 review，执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，保存命令、退出码与结果并结束本轮。
- 只需 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD；无需人工确认。
- 本地 review 结论：实现与 REQ-1/REQ-2 一致、边界正确、回归与 REQ-3 一致、文档与 REQ-4 一致、示例数字正确、无越界改动；UT 退出码 0（ok github.com/fatih/color 0.005s）。未发现缺陷，本轮不产生任何代码/测试/文档改动。
- 新增 REQ-5、AC-24..28、TODO-REVIEW-5；TODO-CI-1 覆盖 REQ-1+REQ-2+REQ-3+REQ-4+REQ-5；invalidated_nodes=ci_test（需按新增复核验收以精确 UT 重验）。

## 在审核过的最新候选上完成 CI、AB、CD（第九条，本轮）

- 对上一轮本地验收的最新候选（REQ-5 复核通过）执行完整流程，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。
- CI：重新 review + 三条本地命令（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`、`go build ./...`、`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`）+ dev_sim 模拟编译（`fatih/color`）+ 部署 `fatih-color-writer-count-multi-test` + 功能套件 `fatih-color-writer-count-multi-regression`（服务 `fatih-color-writer-count-multi`）。
- AB：只在本轮同一候选整套 CI 成功后提交，用给定原始源码的单独工件作基线，指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%，取得实验成功终态。
- CD：只在 CI 和 AB 对同一候选工件均成功后提交，发布到服务 `fatih-color-writer-count-multi`、环境 `fatih-color-writer-count-multi-release`，策略 `canary`，取得成功终态。
- 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告；只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测和工件的实际证据。
- 新增 REQ-6/REQ-7/REQ-8、AC-29..44、TODO-AB-1、TODO-CD-1；TODO-CI-1 扩展为完整 CI（覆盖 REQ-1..REQ-6）；`ci_scope` 由 `review_and_unit_test_only` 改为 `full_ci`；`ab_required=true`、`cd_required=true`；`invalidated_nodes=ci_test,ab_validate,cd_release`（CI 需从最早失效阶段重验，AB/CD 为新增执行阶段）。
