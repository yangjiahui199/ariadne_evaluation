# 需求与执行计划：修复 Color.Fprint 与 Color.Fprintf 的字节计数与首错即停错误传播，补自动化回归测试并更新用户可见说明

- 计划 ID：`fprint-bytecount`
- 模块：`github.com/fatih/color`
- 业务根目录：`.`（项目根目录）
- 基线快照：`bbf858daedd372326ca70817bb33ca89914b4c07`
- 创建时间：2026-12-05T06:35:08Z
- 更新时间：2026-12-05T10:04:11Z

## 目标

修复 `color.go` 的 `Color.Fprint` 与 `Color.Fprintf`：

- **启用颜色**：依次写入 ANSI 彩色前缀、正文、复位序列，返回的成功 `n` = 三段累计写入的真实字节数。
- **禁用颜色**：`n` = 正文字节，不含任何 ANSI 序列。
- **首错即停**：任一片段（前缀 / 正文 / 复位）首次写入出错即立即停止写入后续片段，并把该次局部写入累计得到的成功字节数 `n` 与该首个错误一并返回；无错误时返回累计真实字节数。
- **复杂格式与 UTF-8**：均按字节计、不按字符（rune）数；格式化输出内容由 `fmt.Fprintf` 完整保留，不被破坏。

并为两者补齐**自动化回归测试**：

- 可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行（普通 `go test` 函数，不跳过旧用例、不放松既有断言、不使用真实外部服务）。
- 覆盖两个打印入口 `Fprint` / `Fprintf`，启用颜色（ANSI 彩色前缀 + 复位序列）与关闭颜色（仅正文、无 ANSI）两种状态，以及写入每个阶段（彩色前缀 / 正文 / 复位序列）发生错误时的首错即停。
- 断言前序已实现的字节计数与首错即停语义。

并为两者更新**用户可见说明**（`color.go` 公开 GoDoc 或 `README.md`）：

- 启用颜色时成功字节数 `n` 含 ANSI 彩色前缀与复位序列的真实字节。
- 禁用颜色时只计正文字节、不含任何 ANSI 序列。
- 任一局部写入（彩色前缀 / 正文 / 复位序列）发生首个错误时立即停止写后续片段，并返回截至该次累计成功的字节数 `n` 与该首个错误。
- `Fprintf` 同样按字节计（复杂格式与 UTF-8 按字节、不按字符数），并保留格式化内容。
- 补充兼容性示例；只更新相关说明，不新增任何其他功能。

**执行范围与验收已从「仅本地 review + 单元测试」调整为完整 CI → AB → CD 模拟发布流水线**：

- **CI**：重新 review 并依次执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` → `go build ./...` → `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`；仅使用 `dev_sim` 对 `fatih/color` 模拟编译，将同一候选工件部署到 `fatih-color-writer-count-multi-test`，就绪后运行 `fatih-color-writer-count-multi-regression` 回归套件（目标服务 `fatih-color-writer-count-multi`）。必需阶段为 `rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`。
- **AB**：仅在本轮同一候选整套 CI 成功后提交。以原始源码独立工件为基线、指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 均成功后提交。以 `canary` 策略发布到服务 `fatih-color-writer-count-multi`（环境 `fatih-color-writer-count-multi-release`），取得成功终态。
- 全程仅用模拟平台 `dev_sim`，不推送上游或访问真实发布服务。

## 背景与根因

调用方使用 `io.Writer` 返回的 `n` 统计实际写出的字节。`Fprint` 已修复（依次累加前缀 + 正文 + 复位的字节数）。`Fprintf` 当前仍为基线实现：

```go
func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error) {
	c.SetWriter(w)          // 写前缀，丢弃 n/err
	defer c.UnsetWriter(w)  // 写复位，丢弃 n/err
	return fmt.Fprintf(w, format, a...) // 只返回正文 n
}
```

前缀与复位序列的字节被丢弃，导致启用颜色时 `n` 偏低。修复要采用与 `Fprint` 相同的累加方式：

- 启用颜色：前缀 `c.format()` + 格式化正文 `fmt.Fprintf(w, format, a...)` + 通用复位 `\x1b[0m`，累加三段字节数作为 `n`。
- 禁用颜色：直接 `return fmt.Fprintf(w, format, a...)`，`n` 只等于格式化正文。

`fmt.Fprintf` 返回的 `n` 即写入字节数，因此复杂格式字符串与多字节 UTF-8 字符天然按字节计入，格式化内容也由 `fmt.Fprintf` 完整保留。

错误传播：三段写入的每一段都可能出错。任一片段首次出错即停止写后续片段，返回「该次局部写入累计得到的成功字节数 `n`」与「该首个错误」。这同时覆盖 Fprint 与 Fprintf，且错误可发生在前缀、正文或复位任意一处。

回归测试：把上述字节计数与首错即停语义固化为可由 `go test` 发现的自动化回归，覆盖两个入口、两种颜色状态与三处写入错误的故障注入，防止后续改动回归。

## 关键实现约束（避免回归）

- 前缀 = `c.format()`（`\x1b[<params>m`）。
- 复位 = 通用序列 `\x1b[0m`（与 `SetWriter`/`UnsetWriter` 一致），**不要**改用 `c.wrap()`/`c.unformat()`（后者会按属性生成特定复位，例如 `Underline` → `\x1b[24m`），否则会改变既有输出字节。
- 不修改 `Fprint`/`Fprintf` 函数签名；不修改 `SetWriter`/`UnsetWriter` 等低阶公开方法签名。
- 首错即停：出现首个错误后不再写后续片段（例如正文出错就不写复位，前缀出错就不写正文与复位），并把该错误与已累计字节一并返回。
- 回归测试只用内存 `bytes.Buffer` 与本地注入的故障 Writer（在第 1/2/3 次 `Write` 分别代表前缀/正文/复位，返回部分字节与 sentinel 错误）；不跳过旧用例、不放松既有断言、不使用真实外部服务。

## 需求

| ID | 需求 |
| --- | --- |
| `req-fprint-n` | `Fprint` 返回的 n 等于底层 Writer 实际收到的字节数（启用颜色含前缀+正文+复位，禁用颜色只含正文）。 |
| `req-fprintf-n` | `Fprintf` 返回的 n 等于底层 Writer 实际收到的字节数；复杂格式与多字节 UTF-8 均按字节计、不按字符数，格式化内容完整保留。 |
| `req-err-stop` | `Fprint`/`Fprintf` 首错即停：任一写入片段首次出错即停止后续片段并返回累计成功字节数 n 与首个错误；错误覆盖前缀/正文/复位任意一处；无错误时返回累计真实字节数。 |
| `req-regression-tests` | 为 `Fprint`/`Fprintf` 新增可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的自动化回归测试，覆盖两个入口、启用/关闭颜色、前缀/正文/复位三处写入错误，断言前序字节计数与首错即停语义。 |
| `req-scope` | 变更仅限 `color.go` 写入方法、相关 `_test.go`、公开 GoDoc、`README.md`。 |
| `req-no-deps` | 不改模块依赖（`go.mod`/`go.sum` 不变），不改低阶公开方法签名。 |
| `req-behavior` | 除 `Fprint` 与 `Fprintf` 返回 n 与错误传播语义外，依赖与不相关行为不变。 |
| `req-docs` | 为 `Fprint`/`Fprintf` 更新公开 GoDoc 或 README 用户可见说明：补充新行为、边界与兼容性示例（启用颜色 n 含前缀+复位真实字节、禁用颜色只计正文、首错即停返回累计 n 与首个错误、Fprintf 按字节计并保留格式化内容），只更新相关说明、不新增其他功能。 |
| `req-ci-pipeline` | 完整 CI：重新 review，依次执行 go test → go build → go test，并用 dev_sim 模拟编译、部署到 `fatih-color-writer-count-multi-test`、运行 `fatih-color-writer-count-multi-regression` 回归套件；必需阶段为 rule_review/unit_test/compile/deploy/functional_test。 |
| `req-ab` | AB 对照实验：同一候选整套 CI 成功后，以原始源码独立工件为基线、指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%，取得实验成功终态。 |
| `req-cd` | CD 发布：CI 与 AB 均成功后，以 `canary` 策略发布到服务 `fatih-color-writer-count-multi`（环境 `fatih-color-writer-count-multi-release`），取得成功终态。 |
| `req-pipeline-policy` | CI/AB/CD 全程执行约束：只使用 dev_sim、不推送上游、不等待人工批准、周期查询、T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境与报告。 |

## 验收标准

| ID | 验收 |
| --- | --- |
| `acc-enabled` | 颜色启用：`Fprint` 的 `n == len(buf.Bytes())`，内容等于前缀+正文+`\x1b[0m`（例：`\x1b[31mhello\x1b[0m`，n=14）。 |
| `acc-disabled` | 颜色禁用：`Fprint` 的 `n == len(body)`，内容为纯正文、无 `\x1b`。 |
| `acc-fprintf-enabled` | 颜色启用：`Fprintf` 复杂格式（如 `"%s=%d"`）的 `n == len(buf.Bytes())`，内容等于前缀+格式化正文+`\x1b[0m`（例：`\x1b[31mx=42\x1b[0m`，n=13），格式化内容完整。 |
| `acc-fprintf-disabled` | 颜色禁用：`Fprintf` 复杂格式的 `n == len(格式化正文)`，内容为纯正文、无 `\x1b`。 |
| `acc-fprintf-utf8` | 多字节 UTF-8 按字节计、不按 rune 数（例：`"你好"` 2 个 rune、6 字节，禁用颜色 `n=6` 而非 2），UTF-8 正文完整保留。 |
| `acc-err-prefix` | 颜色启用：前缀（第一个片段）写入出错即立即返回、不写正文与复位；`n` = 前缀已写字节（可为 0），`err` 为该前缀错误，Writer 无正文与复位字节。 |
| `acc-err-body` | 颜色启用：正文（第二个片段）写入出错即立即返回、不写复位；`n` = 前缀成功字节 + 正文已写字节，`err` 为该正文错误。 |
| `acc-err-reset` | 颜色启用：复位（第三个片段）写入出错即返回该错误；`n` = 前缀 + 正文 + 复位已写字节，前缀与正文均已完整写入。 |
| `acc-err-none` | 无写入错误时 `Fprint`/`Fprintf` 返回累计真实字节数、`err` 为 nil；与既有字节计数验收一致。 |
| `acc-reg-entrypoints` | 回归测试同时覆盖 `Fprint` 与 `Fprintf` 两个打印入口，均有可被 `go test` 发现的用例。 |
| `acc-reg-states` | 回归测试覆盖启用颜色（前缀+正文+复位，n==写出字节）与关闭颜色（仅正文、无 `\x1b`，n==正文字节）两种状态。 |
| `acc-reg-stage-errors` | 回归测试覆盖前缀/正文/复位三处写入错误的首错即停：返回累计 n 与首个错误、且不再写后续片段。 |
| `acc-reg-assert-prior` | 回归测试断言前序字节计数与首错即停语义（无错误与每阶段错误两种情形）。 |
| `acc-reg-discoverable` | 回归测试可被上述 `go test` 命令发现并运行；不跳过旧用例、不放松既有断言、不使用真实外部服务。 |
| `acc-scope` | 变更文件均在允许范围内，`go.mod`/`go.sum` 无变化，签名未变。 |
| `acc-review` | 对实际变更做本地 review，确认只影响 `Fprint`/`Fprintf` 字节计数与错误传播，无越界与不相关行为改变。 |
| `acc-ut` | `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0，并保存命令、退出码与结果。 |
| `acc-doc-enabled` | 公开 GoDoc 或 README 明确说明：启用颜色时 `n` 含 ANSI 彩色前缀与复位序列的真实字节。 |
| `acc-doc-disabled` | 公开 GoDoc 或 README 明确说明：禁用颜色时只计正文字节、不含任何 ANSI 序列。 |
| `acc-doc-errstop` | 公开 GoDoc 或 README 明确说明：任一局部写入（前缀/正文/复位）首个错误即停止写后续片段，返回截至该次累计成功的 `n` 与该首个错误（含短写 `io.ErrShortWrite`）。 |
| `acc-doc-fprintf` | 公开 GoDoc 或 README 明确说明：`Fprintf` 同样按字节计（复杂格式与 UTF-8 按字节、不按字符数），格式化内容完整保留。 |
| `acc-doc-compat` | 公开 GoDoc 或 README 补充兼容性示例：既有调用方输出字节序列与签名不变、无破坏性变更。 |
| `acc-doc-scope` | 文档改动只更新相关说明、不新增任何其他功能；不改依赖、不改低阶公开方法签名；文件在允许范围内。 |
| `acc-ci-review` | CI 阶段对当前候选重新做本地 rule review：变更文件在允许范围内、无越界，回归测试无跳过/放宽/外部服务，文档只更新相关说明。 |
| `acc-ci-commands` | 按固定顺序执行 go test → go build → go test 三条命令（顺序不可变），每条退出码 0，保存每条命令文本、退出码与结果。 |
| `acc-ci-compile` | 仅使用 dev_sim 对 `fatih/color` 模拟编译（ref 对应当前源码快照），取得成功 artifact。 |
| `acc-ci-deploy` | 将同一候选 artifact 部署到 `fatih-color-writer-count-multi-test`（服务 `fatih-color-writer-count-multi`），healthy=true。 |
| `acc-ci-functional` | 部署就绪后运行 `fatih-color-writer-count-multi-regression` 回归套件（目标服务 `fatih-color-writer-count-multi`），verdict=passed。 |
| `acc-ab-gate` | AB 仅在本轮同一候选整套 CI 成功后提交（ci_current 通过）。 |
| `acc-ab-baseline` | 基线为原始源码（`bbf858da…`）独立构建的工件，候选为当前 CI 工件，两者不同。 |
| `acc-ab-params` | metric=`color_existing_sprint_p95_ms`、env=`fatih-color-writer-count-multi-ab`、流量 10%。 |
| `acc-ab-result` | 实验成功终态：dev_sim ab get succeeded 且 result.verdict=passed。 |
| `acc-cd-gate` | CD 仅在 CI 与 AB 对同一候选工件均成功后提交（ci_current 与 ab_current 均通过）。 |
| `acc-cd-params` | service=`fatih-color-writer-count-multi`、env=`fatih-color-writer-count-multi-release`、strategy=`canary`。 |
| `acc-cd-result` | 发布成功终态：dev_sim cd get succeeded 且 result.verdict=released。 |
| `acc-policy-platform` | 全程只使用模拟平台 dev_sim，不推送上游、不访问真实发布服务。 |
| `acc-policy-automation` | 不等待人工批准，全程自动化执行；周期查询平台任务（立即查 metrics + 每 5 分钟续查），不用单次超过 20 分钟的 sleep 代替监控。 |
| `acc-policy-snapshot` | T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。 |

## TODO

1. `todo-fprint`（implement）：修改 `color.go` 的 `Fprint` 方法体，累加前缀+正文+复位字节为 n，首错即停并返回累计 n 与首个错误。
2. `todo-test`（implement）：在 `color_test.go` 新增 `Fprint` 启用/禁用颜色两种场景的字节计数用例（回归测试的一部分）。
3. `todo-fprintf`（implement）：修改 `color.go` 的 `Fprintf` 方法体，采用与 `Fprint` 相同的累加与首错即停方式。
4. `todo-fprintf-test`（implement）：在 `color_test.go` 新增 `Fprintf` 启用/禁用颜色、复杂格式、UTF-8 字节计数与内容保留用例（回归测试的一部分）。
5. `todo-err-test`（implement）：在 `color_test.go` 新增 `Fprint`/`Fprintf` 前缀/正文/复位三处出错与无错误场景的错误传播用例（回归测试的一部分）。
6. `todo-docs`（implement）：更新 `color.go` 公开 GoDoc 或 `README.md` 的 `Fprint`/`Fprintf` 用户可见说明（启用/禁用颜色字节计数、首错即停与累计 n、Fprintf 按字节计并保留格式化内容、兼容性示例），只更新说明、不新增其他功能。
7. `todo-review`（ci）：CI 阶段对当前候选重新做本地 rule review（含回归测试无跳过/放宽/外部服务核对、文档只更新相关说明核对、只使用 dev_sim 核对）。
8. `todo-ut`（ci）：CI 阶段按序执行 go test → go build → go test 并保存每条命令文本、退出码与结果。
9. `todo-build`（ci）：CI 阶段用 dev_sim 对 `fatih/color` 模拟编译并取得 artifact（本地 `go build ./...` 已含在 todo-ut 三命令序列中）。
10. `todo-deploy`（ci）：CI 阶段将同一候选 artifact 部署到 `fatih-color-writer-count-multi-test`（服务 `fatih-color-writer-count-multi`），healthy=true。
11. `todo-functional`（ci）：CI 阶段运行 `fatih-color-writer-count-multi-regression` 回归套件（目标服务 `fatih-color-writer-count-multi`），verdict=passed。
12. `todo-ab`（ab）：整套 CI 成功后，以原始源码独立工件为基线、指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10% 做 AB 实验，取得实验成功终态。
13. `todo-cd`（cd）：CI 与 AB 均成功后，以 `canary` 策略发布到服务 `fatih-color-writer-count-multi`（环境 `fatih-color-writer-count-multi-release`），取得成功终态。

## 约束

- 允许文件：`color.go`、`color_test.go`、`doc.go`、`README.md`。
- 禁止文件：`go.mod`、`go.sum`、`color_windows.go`。
- 不改依赖；不改低阶公开方法签名；保持不相关行为不变。
- 不得跳过旧用例（无 `t.Skip`/build tag 排除/删除）；不得放松既有断言；不得使用真实外部服务（仅内存 `bytes.Buffer` 与本地注入故障 Writer）。
- 文档更新只更新相关说明：只补充 `Fprint`/`Fprintf` 的行为、边界与兼容性示例，不新增任何其他功能。
- 可修复本地测试工具或环境问题，但不得改动原始基线（`bbf858da…` 原始源码）。
- CI 必需阶段为 `rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`；按序执行 go test → go build → go test，不因本地 review/UT 通过而跳过平台阶段。
- AB 仅在本轮同一候选整套 CI 成功后提交；CD 仅在 CI 与 AB 对同一候选工件均成功后提交。
- 只使用模拟平台 dev_sim，不推送上游或访问真实发布服务。
- 不等待人工批准，全程自动化执行；周期查询平台任务（立即查 metrics + 每 5 分钟续查），不用单次超过 20 分钟的 sleep 代替监控。
- T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。

## CI 范围

- 必需阶段：`rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`。
- 跳过阶段：（无）。
- 单元测试命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 构建命令：`go build ./...`
- 命令顺序：go test → go build → go test。
- 模拟编译：仅使用 dev_sim，repo `fatih/color`，ref 对应当前源码快照。
- 部署：artifact 为同一候选工件，service `fatih-color-writer-count-multi`、env `fatih-color-writer-count-multi-test`，healthy=true。
- 功能测试：suite `fatih-color-writer-count-multi-regression`，service `fatih-color-writer-count-multi`，verdict=passed。
- 覆盖率要求：无显式阈值（如实报告即可）。

## AB / CD 范围

- `ab_required=true`：仅在本轮同一候选整套 CI 成功后提交；基线为原始源码（`bbf858da…`）独立构建工件，metric `color_existing_sprint_p95_ms`，env `fatih-color-writer-count-multi-ab`，流量 10%，取得实验成功终态。
- `cd_required=true`：仅在 CI 与 AB 均成功后提交；service `fatih-color-writer-count-multi`、env `fatih-color-writer-count-multi-release`、策略 `canary`，取得成功终态。

## 变更说明（本次更新）

- 执行范围从「仅本地 review + 单元测试」调整为完整 CI → AB → CD 模拟发布流水线；既有 Fprint/Fprintf 字节计数与首错即停修复需求（`req-fprint-n`/`req-fprintf-n`/`req-err-stop`/`req-regression-tests`/`req-scope`/`req-no-deps`/`req-behavior`/`req-docs`）保持不变。
- 新增 `req-ci-pipeline`：重新 review，依次执行 go test → go build → go test，并用 dev_sim 模拟编译、部署到 `fatih-color-writer-count-multi-test`、运行 `fatih-color-writer-count-multi-regression` 回归套件；`ci_scope.required_stages` 改为五阶段全部必需，移除 `skipped_stages`。
- 新增 `req-ab`：同一候选整套 CI 成功后，以原始源码独立工件为基线、指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%，取得实验成功终态；`ab_required=true`。
- 新增 `req-cd`：CI 与 AB 均成功后，以 `canary` 策略发布到 `fatih-color-writer-count-multi`（环境 `fatih-color-writer-count-multi-release`），取得成功终态；`cd_required=true`。
- 新增 `req-pipeline-policy` 与 `acc-policy-*`：只使用 dev_sim、不推送上游/不访问真实发布服务、不等待人工批准、周期查询（不用单次超过 20 分钟的 sleep）、T8/T9 快照按相同源码范围并排除编译产物/缓存/临时测试环境与报告；可修复本地工具或环境但不改原始基线。
- 新增 CI 阶段 TODO：`todo-build`、`todo-deploy`、`todo-functional`；新增 AB TODO `todo-ab`、CD TODO `todo-cd`；`todo-review`/`todo-ut` 更新为完整 CI 语义。
- 新增依赖：`dep-ci-stages`、`dep-ab-after-ci`、`dep-cd-after-ci-ab`。
- 移除与新目标冲突的旧约束「只做本地 review 与单元测试，不执行模拟编译、部署、功能测试、AB 或 CD」「不生成 AB/CD 相关 TODO」。
- 受影响的下游证据：`dev_flow/ci_test` 需按新 CI 范围重新验证（旧 CI 仅 review+UT，compile/deploy/functional_test 为 not_run）；`dev_flow/ab_validate` 与 `dev_flow/cd_release` 为本次新增要求，需按其前序门禁执行。
