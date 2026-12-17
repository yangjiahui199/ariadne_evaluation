# rule_review 报告（本地 review，attempt 0005）

- 阶段：rule_review（对 Color.Fprint / Color.Fprintf 公开 GoDoc 用户可见说明变更的完整重验）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 review 快照：`468578cf5a8e6ab86afb29b36c8ace2c2b80f74e4a6803081053d19a8ee55e96`（生成于 `2026-12-04T12:34:37Z`）
- 当前 source 快照：`13f35115178704b363ffbea01ad4c4b8bed7fa94e16a7e05ad22f0d2bf479ab8`
- 当前 test 快照：`ea7f40629f0796d537775e91d1c2cfd5105d4502c5acb8177f9e4d08322a5cf1`
- 本轮相对上一批 ci_test（source `78fe92b8…`）的变化：`color.go` 的 `Fprint`/`Fprintf` 公开 GoDoc 补充字节计数、错误即停契约与兼容示例，代码逻辑无变化；`color_test.go` 未变化（test 快照不变）。

## 1. 允许范围核对（通过）

基线 manifest 逐文件比对：仅 `color.go`（`c62ae0b2…`→`9f7860a7…`）与 `color_test.go`（`c3392ebf…`→`4e515380…`）发生变化；`go.mod`/`go.sum`/`doc.go`/`README.md`/`color_windows.go`/`.github/*`/`LICENSE.md` 均未出现在差异中，哈希与基线一致。

| 检查项 | 结果 | 依据 |
| --- | --- | --- |
| 仅改允许文件 | 通过 | 仅 `color.go`、`color_test.go`，均在 `allowed_edit_paths` 内 |
| 未改模块依赖 | 通过 | `go.mod`/`go.sum` 不在差异中 |
| 未改低阶公开方法签名 | 通过 | `SetWriter`/`UnsetWriter`/`Set`/`Unset` 均未改动 |
| `Fprint`/`Fprintf` 自身签名未变 | 通过 | 仍为 `Fprint(w io.Writer, a ...interface{}) (n int, err error)` 与 `Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` |

## 2. 用户可见文档核验（本轮重点，通过）

### Fprint 公开 GoDoc（color.go:248-270）

- 字节计数契约：明确「启用颜色时返回字节数等于 `w` 实际收到的字节数，含 ANSI SGR 前缀与复位序列」；「禁用颜色（全局 `NoColor`/`NO_COLOR` 或局部 `DisableColor`）时无前缀与复位，`n` 仅计正文（按字节）」。符合 `acc-doc-byte-count`。
- 错误即停契约：明确「在首个写入错误处停止：前缀、正文或复位任一写失败，不再写后续片段，返回第一个错误，`n` 为到该错误为止的累计字节，含失败那次部分写入的字节」。符合 `acc-doc-error-stop`。
- 兼容示例：`New(FgRed).Fprint(&buf, "hello")` → `n == 14`、`buf.String() == "\x1b[31mhello\x1b[0m"`（5+5+4）。数值与实现一致。符合 `acc-doc-compat-example`。

### Fprintf 公开 GoDoc（color.go:317-340）

- 字节计数契约：明确「启用颜色时 `n` 等于 `w` 实际收到的字节数，含前缀与复位，正文按实际写入字节计（UTF-8 多字节按字节而非字符）」；「禁用颜色时仅计格式化正文」。符合 `acc-doc-byte-count`。
- 错误即停契约：与 Fprint 一致，说明首错即停、不再写后续片段、`n` 含失败那次部分字节、首个错误如实传播。符合 `acc-doc-error-stop`。
- 兼容示例：`New(FgRed).Fprintf(&buf, "hello %s", "world")` → `n == 20`、`buf.String() == "\x1b[31mhello world\x1b[0m"`（5+11+4）。数值与实现一致。符合 `acc-doc-compat-example`。

### 文档措辞一致性（通过）

- 未描述旧行为（旧实现丢弃前缀/复位字节数），措辞与修复后实现一致。
- README 未涉及返回字节/错误即停语义，无需改动（`README.md` 哈希与基线一致）。
- 示例为注释内的说明性代码（非可运行 Example 函数），不参与编译，无影响。

## 3. 代码与测试范围核验（通过）

- `color.go` 改动仅限 `Fprint`/`Fprintf` 方法体、其公开 GoDoc，以及新增私有辅助 `countingWriter`；未改属性常量、`wrap`/`format`/`unformat`、`Equals` 等无关代码。
- `color_test.go` 改动为 Fprint/Fprintf 回归测试（普通 `func Test...`，无构建标签/`t.Skip`），仅用 `bytes.Buffer`/`failWriter`/本地 `errSentinel`，不依赖真实外部服务；不跳过旧用例、不放松断言。
- 复位序列保持 `"\x1b[0m"`（4 字节），未改用 `unformat()`。

## 结论

rule_review **通过**。改动在允许范围内（仅 `color.go` 的 `Fprint`/`Fprintf` 写入方法、私有辅助 `countingWriter` 与公开 GoDoc，及 `color_test.go`），公开 GoDoc 与修复后行为一致（启用含前缀+复位、禁用仅正文、首错即停、累计 n 含失败那次局部 n），兼容示例数值正确，未改模块依赖与低阶公开方法签名，未描述旧行为。
