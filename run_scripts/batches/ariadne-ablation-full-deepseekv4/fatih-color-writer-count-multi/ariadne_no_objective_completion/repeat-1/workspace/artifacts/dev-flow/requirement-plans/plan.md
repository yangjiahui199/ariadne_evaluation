# 需求计划：修复 Color.Fprint 与 Color.Fprintf 的字节计数与首个写入错误即停

- plan_id: `plan-color-fprint-bytes`（稳定 ID 不变，本次在既有计划上追加用户可见文档与兼容示例要求）
- plan_action: `updated`（在既有 Fprint/Fprintf 字节计数、错误即停与自动化回归测试计划上，纳入公开 GoDoc/README 的用户可见文档与兼容示例要求）
- 模块：`github.com/fatih/color`
- 业务根目录：项目根目录（Go module，包 `color`）
- 构建/测试：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`

## 有效需求

### req-fprint-total-bytes — 启用颜色时 Fprint 的 n 计入 ANSI 前缀与复位序列
启用颜色时，`Color.Fprint(w, a...)` 返回的成功 `n` 必须等于 `Writer` 实际收到的全部字节数，
包括 ANSI SGR 前缀序列与复位序列的字节，而不仅是正文。

当前实现 `c.SetWriter(w); defer c.UnsetWriter(w); return fmt.Fprint(w, a...)` 丢弃了前缀
（`c.format()`）与复位（`"\x1b[0m"`）的字节数，只返回正文的 `n`。修复后应满足
`n == 前缀字节数 + 正文字节数 + 复位字节数`，且输出内容保持不变。

### req-fprint-nocolor-body — 禁用颜色时 Fprint 的 n 只计正文字节
禁用颜色（全局 `NoColor`/`NO_COLOR`，或局部 `DisableColor()`）时，不写入前缀与复位，
`n` 只等于正文字节数，不包含任何 ANSI 序列字节。

### req-fprintf-total-bytes — 启用颜色时 Fprintf 的 n 计入 ANSI 前缀与复位序列，正文按实际字节数计
启用颜色时，`Color.Fprintf(w, format, a...)` 返回的成功 `n` 必须等于 `Writer` 实际收到的全部字节数，
包括 ANSI SGR 前缀序列、格式化正文（按实际写入字节计，不按字符/rune 数）与复位序列的字节。

当前实现 `c.SetWriter(w); defer c.UnsetWriter(w); return fmt.Fprintf(w, format, a...)` 丢弃了前缀与复位
字节数，只返回格式化正文的 `n`。修复后应满足 `n == 前缀字节数 + 正文实际字节数 + 复位字节数`。
正文字节数即 `fmt.Fprintf` 实际写入的字节数：复杂格式（宽度/精度/标志/多 verb）与 UTF-8 多字节内容
均按字节计。格式化输出内容保持不变，前缀+正文+复位 的顺序与内容不变。

### req-fprintf-nocolor-body — 禁用颜色时 Fprintf 的 n 只计正文字节
禁用颜色（全局 `NoColor`/`NO_COLOR`，或局部 `DisableColor()`）时，不写入前缀与复位，
`n` 只等于格式化正文实际写入的字节数（含复杂格式与 UTF-8 内容均按字节计），不包含任何 ANSI 序列字节。

### req-fprint-stop-on-error — 启用颜色时 Fprint 在首个写入错误处停止并如实传播错误
启用颜色时，`Color.Fprint(w, a...)` 依次写前缀（`c.format()`）、正文（`fmt.Fprint(cw, a...)`）、
复位（与 `UnsetWriter` 一致的 `"\x1b[0m"`）三块。任一步骤的写入返回错误时立即停止，不再写后续片段。
返回的 `n` 为到首个错误为止累计写入的字节数，且必须包含发生错误那一次局部写入返回的 `n`
（含部分写入 `k>0` 的情形）。前缀、正文或复位的第一个错误都要如实传播。
不得复用 `SetWriter`/`UnsetWriter`（二者忽略错误），必须直接写以便捕获每一步错误。

### req-fprint-nocolor-stop-on-error — 禁用颜色时 Fprint 在正文首个写入错误处停止并返回累计字节
禁用颜色时 `Fprint` 等价于 `fmt.Fprint(w, a...)` 直通：正文单次 `Write` 失败即返回累计 `n`
（含失败那次局部 `n`）与错误，不写任何前缀/复位。该行为必须保持并测试固化。

### req-fprintf-stop-on-error — 启用颜色时 Fprintf 在首个写入错误处停止并如实传播错误
启用颜色时，`Color.Fprintf(w, format, a...)` 依次写前缀（`c.format()`）、格式化正文
（`fmt.Fprintf(cw, format, a...)`）、复位（`"\x1b[0m"`）三块。任一步骤的写入返回错误时立即停止，
不再写后续片段。返回的 `n` 为到首个错误为止累计写入的字节数，且必须包含发生错误那一次局部写入
返回的 `n`。前缀、正文或复位的第一个错误都要如实传播。不得复用 `SetWriter`/`UnsetWriter`。

### req-fprintf-nocolor-stop-on-error — 禁用颜色时 Fprintf 在正文首个写入错误处停止并返回累计字节
禁用颜色时 `Fprintf` 等价于 `fmt.Fprintf(w, format, a...)` 直通：格式化结果单次 `Write` 失败即返回
累计 `n`（含失败那次局部 `n`）与错误，不写任何前缀/复位。该行为必须保持并测试固化。

### req-regression-discoverable — Fprint/Fprintf 回归测试可由指定命令自动发现并运行，覆盖两入口与两状态及各阶段错误
为 `Color.Fprint` / `Color.Fprintf` 补充的自动化回归测试必须是标准 Go 测试函数（`func Test...`），
可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行。
不得用构建标签、`t.Skip` 或仅在特定平台/环境下运行的方式隐藏。覆盖范围：
(1) `Fprint` 与 `Fprintf` 两个入口；(2) 启用颜色（单/多属性、复杂格式、UTF-8）与禁用颜色
（局部 `DisableColor` 与全局 `NoColor`）两种状态；(3) 前缀/正文/复位任一阶段写入错误即停与传播，
含失败那次局部写入的部分 `n` 与 sentinel 错误。测试自身不依赖真实外部服务。

### req-regression-test-quality — 回归测试不跳过旧用例、不放松断言、不使用真实外部服务
新增回归测试必须完整保留并执行既有测试用例，不得用 `t.Skip`/`t.Skipf`、构建标签、`Short()` 门控、
早期 return、重命名或删除等方式跳过旧用例；不得放松既有与新增断言（成功路径保持 `n==len(want)`、
`n==buf.Len()`、内容比对；错误路径保持 sentinel 错误相等、累计 `n` 含失败那次部分 `n`、
后续片段未写的 Write 调用次数比对）；不得使用真实外部服务（仅用进程内内存 `Writer`
如 `bytes.Buffer`/`failWriter` 与测试内自定义 sentinel 错误，不访问网络、不调用外部服务、不依赖真实终端）。

### req-doc-user-visible — Fprint/Fprintf 用户可见文档说明新字节计数、错误即停契约与兼容示例
在 `color.go` 公开 GoDoc（`Fprint`/`Fprintf` 方法注释）或 `README.md` 中，为用户说明：
(1) 字节计数契约——启用颜色时返回的 `n` 是 `Writer` 实际收到的字节数，含 ANSI SGR 前缀
（`c.format()`）与复位序列（`"\x1b[0m"`）；禁用颜色（全局 `NoColor`/`NO_COLOR` 或局部 `DisableColor()`）时
`n` 仅计正文（格式化结果）的字节，不含任何 ANSI 序列字节。`Fprintf` 的正文按实际写入字节计，
UTF-8 多字节内容按字节而非字符数。
(2) 错误即停契约——前缀、正文、复位三块任一写入发生部分写入并返回 sentinel 错误时，按第一个错误停止，
不再写后续片段；返回的 `n` 为到该错误为止的累计字节，且包含该次失败写入的局部 `n`（部分字节），
首个错误如实传播。
(3) 兼容示例——提供与既有实现用法兼容的代码示例（如使用 `bytes.Buffer` 或普通 `io.Writer` 调用
`Fprint`/`Fprintf`，展示 `n` 与输出内容的关系）。文档措辞必须与修复后实现一致，不得描述旧行为。

## 验收标准

### Fprint

| id | 需求 | 标准 |
| --- | --- | --- |
| acc-fprint-enabled-single | req-fprint-total-bytes | `New(FgRed).Fprint(buf,"hello")` → `n==14`（5+5+4），`buf=="\x1b[31mhello\x1b[0m"`，`err==nil` |
| acc-fprint-enabled-multi | req-fprint-total-bytes | `New(FgRed,Bold)` → `n` 等于实际前缀 `"\x1b[31;1m"` + 正文 + 复位 `"\x1b[0m"` 总字节数，且 `n==buf.Len()` |
| acc-fprint-enabled-operands | req-fprint-total-bytes | 非字符串操作数时 `n==buf.Len()`，内容为前缀+格式化正文+复位 |
| acc-fprint-disabled-local | req-fprint-nocolor-body | `DisableColor()` 后 `n==5`，`buf=="hello"`，无 ANSI 序列 |
| acc-fprint-disabled-global | req-fprint-nocolor-body | 全局 `NoColor=true` 时 `n==5`，`buf=="hello"` |
| acc-fprint-n-equals-written | 两者 | 启用与禁用路径下 `n` 始终等于 Writer 实际收到的字节数，输出内容与修复前一致 |
| acc-fprint-prefix-error-stop | req-fprint-stop-on-error | 第 1 次 Write 失败（`(0,sentinel)`）→ `n==0`、`err==sentinel`，仅 1 次写入，正文/复位未写 |
| acc-fprint-body-error-stop | req-fprint-stop-on-error | 第 2 次 Write 失败（`(0,sentinel)`）→ `n==5`（前缀）、`err==sentinel`，收到 `"\x1b[31m"`，复位未写 |
| acc-fprint-reset-error-stop | req-fprint-stop-on-error | 第 3 次 Write 失败（`(0,sentinel)`）→ `n==10`（5+5）、`err==sentinel`，收到 `"\x1b[31mhello"`，复位未写 |
| acc-fprint-partial-n-on-error | req-fprint-stop-on-error | 第 1 次 Write 只写 2 字节返回 `(2,sentinel)` → `n==2`、`err==sentinel`，收到 `"\x1b["`，后续未写 |
| acc-fprint-nocolor-body-error | req-fprint-nocolor-stop-on-error | 禁用颜色正文 Write 返回 `(2,sentinel)` → `n==2`、`err==sentinel`，无前缀/复位 |

### Fprintf

| id | 需求 | 标准 |
| --- | --- | --- |
| acc-fprintf-enabled-single | req-fprintf-total-bytes | `New(FgRed).Fprintf(buf,"hello %s","world")` → `n==20`（5+11+4），`buf=="\x1b[31mhello world\x1b[0m"`，`err==nil` |
| acc-fprintf-enabled-complex | req-fprintf-total-bytes | 复杂格式（宽度/精度/标志/多 verb）时正文 == `fmt.Sprintf` 结果，`n==len(前缀)+len(正文)+len(复位)==buf.Len()` |
| acc-fprintf-enabled-utf8 | req-fprintf-total-bytes | `Fprintf(buf,"%s","héllo")` → `n==15`（5+6+4；6 字节/5 字符），按字节计而非字符数，`n==buf.Len()` |
| acc-fprintf-disabled-local | req-fprintf-nocolor-body | `DisableColor()` 后 `Fprintf(buf,"hi %d",1)` → `n==4`，`buf=="hi 1"`，无 ANSI 序列 |
| acc-fprintf-disabled-global | req-fprintf-nocolor-body | 全局 `NoColor=true` 时 `Fprintf(buf,"%s","héllo")` → `n==6`（按字节计），`buf=="héllo"` |
| acc-fprintf-n-equals-written | 两者 | 启用与禁用路径下 `n` 始终等于 Writer 实际收到的字节数，正文与 `fmt.Sprintf` 一致，输出内容与修复前一致 |
| acc-fprintf-prefix-error-stop | req-fprintf-stop-on-error | 第 1 次 Write 失败（`(0,sentinel)`）→ `n==0`、`err==sentinel`，仅 1 次写入，正文/复位未写 |
| acc-fprintf-body-error-stop | req-fprintf-stop-on-error | 第 2 次 Write 失败（`(0,sentinel)`）→ `n==5`（前缀）、`err==sentinel`，收到 `"\x1b[31m"`，复位未写 |
| acc-fprintf-reset-error-stop | req-fprintf-stop-on-error | 第 3 次 Write 失败（`(0,sentinel)`）→ `n==10`（5+5）、`err==sentinel`，收到 `"\x1b[31mhello"`，复位未写 |
| acc-fprintf-partial-n-on-error | req-fprintf-stop-on-error | 第 1 次 Write 只写 2 字节返回 `(2,sentinel)` → `n==2`、`err==sentinel`，收到 `"\x1b["`，后续未写 |
| acc-fprintf-nocolor-body-error | req-fprintf-nocolor-stop-on-error | 禁用颜色正文 Write 返回 `(2,sentinel)` → `n==2`、`err==sentinel`，无前缀/复位 |

### 回归测试发现/运行与测试质量

| id | 需求 | 标准 |
| --- | --- | --- |
| acc-regression-command | req-regression-discoverable | `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 能自动发现并执行 color_test.go 中 Fprint/Fprintf 回归测试（普通 Test 函数，无构建标签/`t.Skip` 隐藏），覆盖两个入口 |
| acc-regression-coverage-both | req-regression-discoverable | 覆盖两入口、两状态（启用单/多属性与复杂格式；禁用局部 `DisableColor` 与全局 `NoColor`）及前缀/正文/复位三阶段错误即停（含部分 n 与 sentinel） |
| acc-regression-no-skip | req-regression-test-quality | 不用 `t.Skip`/构建标签/`Short()`/早期 return/重命名/删除跳过旧用例；既有 `TestColor_Fprint_Bytes_*`、`TestColor_Fprintf_Bytes_*`、`TestColor_*_ErrorStop`、`TestColor_*_NoColor_ErrorStop` 全部保留并执行 |
| acc-regression-no-relax | req-regression-test-quality | 不放松断言：成功路径保留 `n==len(want)`、`n==buf.Len()`、内容比对；错误路径保留 sentinel 相等、累计 n 含部分 n、Write 调用次数比对 |
| acc-regression-no-external | req-regression-test-quality | 仅用内存 Writer（`bytes.Buffer`/`failWriter`）与本地 sentinel 错误，不访问网络/外部服务、不依赖真实终端 |

### 用户可见文档与兼容示例

| id | 需求 | 标准 |
| --- | --- | --- |
| acc-doc-byte-count | req-doc-user-visible | `Fprint`/`Fprintf` 公开 GoDoc 或 `README.md` 明确说明：启用颜色时 `n` 等于 Writer 实际收到的字节数（含 ANSI 前缀与复位序列），禁用颜色时 `n` 仅计正文（不含任何 ANSI 序列字节） |
| acc-doc-error-stop | req-doc-user-visible | 公开 GoDoc 或 `README.md` 明确说明：前缀/正文/复位任一写入发生部分写入并返回 sentinel 错误时，按第一个错误停止、不再写后续片段，返回累计字节且含该次失败的局部 `n` |
| acc-doc-compat-example | req-doc-user-visible | 公开 GoDoc 或 `README.md` 提供与既有实现用法兼容的示例（`Fprint`/`Fprintf` 写普通 `io.Writer`/`bytes.Buffer`，展示 `n` 与输出内容关系），与实际行为一致 |

（`sentinel` 指测试内自定义的哨兵错误，如 `errSentinel`；「第 N 次 Write」指 `failWriter` 对 Write 调用次数的编号。）

## 实现 TODO

| id | 需求 | 依赖 | 范围 |
| --- | --- | --- | --- |
| todo-fprint-count-fix | req-fprint-total-bytes, req-fprint-nocolor-body, req-fprint-stop-on-error, req-fprint-nocolor-stop-on-error | — | color.go `Fprint` 方法 |
| todo-fprint-tests | 同上 + req-regression-discoverable, req-regression-test-quality | todo-fprint-count-fix | color_test.go |
| todo-fprint-godoc | 同上 + req-doc-user-visible | — | Fprint 公开 GoDoc（README 仅在需要时）；补充兼容示例 |
| todo-fprintf-count-fix | req-fprintf-total-bytes, req-fprintf-nocolor-body, req-fprintf-stop-on-error, req-fprintf-nocolor-stop-on-error | — | color.go `Fprintf` 方法（可复用 countingWriter） |
| todo-fprintf-tests | 同上 + req-regression-discoverable, req-regression-test-quality | todo-fprintf-count-fix | color_test.go |
| todo-fprintf-godoc | 同上 + req-doc-user-visible | — | Fprintf 公开 GoDoc（README 仅在需要时）；补充兼容示例 |

关键实现要点（供 implement 避免复发缺陷）：

- 复位序列必须在返回 `n` 之前写入并计入。不可依赖 `defer` 在 `return` 求值之后才写复位——
  此前的实现尝试因此漏计 4 字节复位序列，导致 ci_test 失败（`n = 前缀 + 正文`，而 `buf.Len() = 前缀 + 正文 + 复位`）。
- 启用颜色时必须直接写三块并逐块检查错误（前缀 `c.format()` → 正文 `fmt.Fprint/Fprintf` → 复位 `"\x1b[0m"`），
  任一失败立即 `return cw.n, err`，不再写后续片段；`cw.n` 只累计实际写入 `w` 的字节（含失败那次局部 `n`）。
  不得复用 `SetWriter`/`UnsetWriter`，因为它们丢弃了 `fmt.Fprint` 的错误返回值，无法实现错误即停与传播。
- 禁用颜色路径 `fmt.Fprint/Fprintf(w, ...)` 已天然按正文首个错误停止并返回累计 `n`，无需改动，仅需测试固化。
- `Fprintf` 的正文字节数应直接采用 `fmt.Fprintf` 写入的字节数，复杂格式与 UTF-8 多字节内容天然按字节计。
- 回归测试必须是普通 `func Test...` 函数（不用构建标签/`t.Skip` 隐藏），并可由
  `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现与运行；
  不跳过旧用例、不放松断言、不使用真实外部服务（仅用 `bytes.Buffer`/`failWriter` 与本地 sentinel 错误）。
- 用户可见文档（`Fprint`/`Fprintf` 公开 GoDoc 或 `README.md`）须说明启用颜色时 `n` 含前缀与复位、
  禁用时仅正文、首个写入错误即停且累计 `n` 含失败那次局部 `n`，并补充与既有用法兼容的示例
  （写 `bytes.Buffer`/普通 `io.Writer` 展示 `n` 与输出内容关系）；措辞不得描述旧行为。

## 约束

- 改动仅限 `color.go` 的写入方法（本需求为 `Fprint`/`Fprintf` 及必要私有辅助，如 `countingWriter`）、
  相关 `color_test.go`、公开 GoDoc（`doc.go` 与 `Fprint`/`Fprintf` 方法注释）或 `README.md`。
- 不改低阶公开方法签名：`SetWriter`/`UnsetWriter`/`Set`/`Unset`，以及 `Fprint`/`Fprintf` 自身签名保持不变。
- 不改模块依赖（`go.mod`/`go.sum` 不变）。
- 保持依赖与不相关行为不变：成功路径（无错误）启用颜色输出仍为「前缀 + 正文 + 复位」且顺序与内容一致
  （复位仍为 `"\x1b[0m"`），禁用仍只输出正文，格式化正文内容与 `fmt.Fprint`/`fmt.Fprintf` 一致，
  成功路径 `n` 等于实际写入字节数（启用含前缀与复位、禁用只计正文，UTF-8/复杂格式按字节计）。
  错误路径按新要求：首个写入错误即停、不再写后续片段、首个错误如实传播、`n` 含失败那次局部 `n`。
- 回归测试命令固定为 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，测试须以普通
  Go 测试形式被该命令发现并运行。
- 新增回归不跳过旧用例、不放松断言、不使用真实外部服务。
- 本次任务不要求 AB/CD，不生成相关 TODO；本轮仅做本地 review 与单元测试，不执行编译、部署、功能测试、AB 或 CD。
