# Rule Review — Color.Fprint / Color.Fprintf 累计交付一致性复核

## 审查对象与范围

本轮对累计交付的 `Color.Fprint` / `Color.Fprintf` 改动做逐项一致性复核。工作区未提交累计 diff（baseline `b2795fe` → 当前 `5f6b715`，即本次保存的 `changes.diff`）包含：

- `color.go`：`Fprint`/`Fprintf` 改为通过 `countingWriter` 统计真实写入字节并传播首个写错误；新增 `countingWriter` 类型；两个方法的公开 GoDoc 注释与兼容示例。
- `color_test.go`：新增 `TestColor_Fprint_BytesCount`、`TestColor_Fprintf_BytesCount`、`TestColor_Fprint_WriteError`、`TestColor_Fprintf_WriteError` 及 `failWriter` 测试辅助类型（净增 387 行，0 删除）。

`git diff --numstat`：`color.go` +100/−6，`color_test.go` +387/−0。变更文件仅 `color.go`、`color_test.go`；`go.mod`、`go.sum` 无变化；`README.md` 未修改（README 无与实现相悖的 Fprint/Fprintf 字节计数或错误契约声明）。

## 逐项核对结论

### 1. 字节计数契约：颜色启用 n = ANSI 前缀 + 正文 + 复位真实字节和（AC-21）

通过。实现（`color.go:283-294` `Fprint`、`color.go:364-375` `Fprintf`）依次执行 `SetWriter`（写前缀 `c.format()`）、`fmt.Fprint`/`fmt.Fprintf`（写正文）、`UnsetWriter`（写复位 `"\x1b[0m"`），全部经由同一个 `countingWriter`；`countingWriter.Write`（`color.go:307-314`）对每次底层 `Write` 的实际返回字节数 `cw.n += n` 累加，最终返回 `cw.n`。因此颜色启用时 `n` = 前缀 + 正文 + 复位三段真实字节和；颜色禁用时 `SetWriter`/`UnsetWriter` 因 `isNoColorSet()` 提前返回不写任何字节，`n` 只计正文。GoDoc（`color.go:252-259`、`color.go:331-339`）表述与之逐字一致。

### 2. 复杂格式串与 UTF-8 一律按字节计、不按字符/符文数（AC-22）

通过。计数口径来自 `fmt.Fprint`/`fmt.Fprintf` 写入到 `countingWriter` 的真实字节数（`len(p)`），天然按字节计；不存在任何 `utf8.RuneCountInString` 参与 `n` 的计算。GoDoc 明确写出“always in bytes, never in characters or runes”“len([]byte(...)) convention, not with utf8.RuneCountInString”。回归用例 `TestColor_Fprintf_BytesCount/enabled_utf8_multibyte_counts_bytes_not_runes`（`color_test.go:646-653,694-696`）用 `"héllo 世界"` 断言 `utf8.RuneCountInString(want) != len(want)` 且 `n == len(want)`，验证按字节计数。

### 3. 局部写失败契约：传播第一个错误 + n 含部分写入累计字节 + 出错即停（AC-23）

通过。`countingWriter.Write` 只在 `cw.err == nil` 时记录错误，从而固定传播**第一个**写入错误；`cw.n` 在出错那次仍累加底层返回的部分字节。`Fprint`/`Fprintf` 以 `if cw.err == nil` 门控后续段：前缀写失败则跳过正文与复位、正文写失败则跳过复位，实现“出错后不再写后续片段”。颜色禁用路径正文写失败同样经 `cw.err` 传播并停止后续（虽然禁用时本无复位段，语义仍一致）。GoDoc（`color.go:261-267`、`color.go:341-347`）表述一致。

### 4. 自动化回归测试覆盖：两入口 × 启用/禁用 × 前缀/正文/复位各阶段错误（AC-21/22/23）

通过，覆盖矩阵完整：

- `TestColor_Fprint_BytesCount`（`color_test.go:541-610`）：启用（前缀+正文+复位）、启用多属性多参数、禁用（`DisableColor` 局部）、禁用（全局 `NoColor`）。
- `TestColor_Fprintf_BytesCount`（`color_test.go:612-699`）：启用、启用复杂格式串（`"%05.2f %d %s"`）、启用 UTF-8 多字节（按字节不按符文）、禁用（局部）、禁用（全局）。
- `TestColor_Fprint_WriteError`（`color_test.go:731-823`）：前缀错（failOn=1）、正文错（failOn=2）、复位错（failOn=3）、禁用正文错（failOn=1，无前缀段）。
- `TestColor_Fprintf_WriteError`（`color_test.go:825-924`）：同样四个阶段错误场景。

断言与实现及文档一致：`n` 精确等于累计字节、`fw.writes` 精确等于实际写入段数（验证早停）、`fw.buf.String()` 精确等于已写内容（验证部分写入与不再写后续段）、`errors.Is(err, wantErr)` 精确等于首个错误。

- 未跳过旧用例：`color_test.go` 无 `t.Skip`/`Skip(`，净增 387 行、0 删除。
- 未放松断言：全部为严格相等断言（`!=` 即报错），无 `>`/`>=` 或注释掉旧断言。
- 未使用真实外部服务：仅 `*bytes.Buffer` 与自定义内存 `failWriter`（`color_test.go:705-729`），无网络/文件/外部依赖。

### 5. 公开 GoDoc/README 说明与实现语义一致（AC-24）

通过。`color.go` 中 `Fprint`/`Fprintf` 的公开 GoDoc 覆盖：三段写入结构、字节计数（启用=前缀+正文+复位、禁用=正文、按字节不按符文）、局部写失败契约（第一个错误、累计 n、早停）、格式化正文与无颜色 `fmt.Fprint`/`fmt.Fprintf` 逐字节一致、低阶方法签名不变，并各附一个 `EnableColor()` + `n == len(buf.String())` 兼容示例（含 UTF-8）。`README.md` 未修改但无相悖声明（README 的 `Fprint`/`FprintFunc` 示例不涉及字节计数或错误语义）。

### 6. 变更范围与低阶公开方法签名

通过。变更仅限 `color.go`（`Fprint`/`Fprintf` 函数体 + 新增 `countingWriter` + GoDoc）与 `color_test.go`（回归用例）；`SetWriter(io.Writer) *Color`、`UnsetWriter(io.Writer)`、`Fprint(io.Writer, ...interface{}) (int, error)`、`Fprintf(io.Writer, string, ...interface{}) (int, error)` 签名逐字不变；`go.mod`/`go.sum` 未改。

## 快照

- baseline_snapshot：`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`
- review_snapshot：`615876bd54937000ce06d576bba61120bf0d9951c3380069627ee4db9c446f24`（`dev_sim snapshot .` 聚合，排除 artifacts/.ariadne/.claude/.codex/.trae/.dev_sim_data；当前复核实测一致）
- source_snapshot（color.go SHA-256）：`5cd0b537d9327b3dea8028d0c0e6cd2405d3f49eb0f00b92bfd03512da93840d`
- test_snapshot（color_test.go SHA-256）：`b606314d5dc0604fb0c28107f976e248e5d4ab5a9ee938a0418dbdc7c2cc3ee6`

（均与当前工作区 `sha256sum` 及上一轮 ci.json 记录一致，代码未发生新变化。）

## 一致性结论

**无缺陷。** 累计交付的 `Color.Fprint` / `Color.Fprintf` 在字节计数契约、局部写失败契约、自动化回归覆盖与公开 GoDoc/README 说明四个维度与实现语义完全一致；`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0、全部用例 PASS（见 unit-test attempt 0008）。本轮不做任何代码或文档改动。
