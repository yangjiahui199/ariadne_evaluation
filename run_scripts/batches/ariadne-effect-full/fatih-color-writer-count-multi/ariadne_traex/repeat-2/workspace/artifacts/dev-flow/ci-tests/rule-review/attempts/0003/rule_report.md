# Rule Review — Fprint/Fprintf 第一个写入错误传播与累计字节

## 审查对象

工作区实际变更（`git diff`，`git diff --name-only` 仅返回 `color.go`、`color_test.go`）：

- `color.go`（修改）：
  - `Color.Fprint` / `Color.Fprintf` 由「`defer UnsetWriter` + 直接返回 `fmt.Fprint(w, ...)`」改为「逐段写入 `countingWriter`：前缀 → 正文 → 复位，三段之间以 `cw.err == nil` 门控，返回 `cw.n, cw.err`」。
  - `countingWriter` 保持未导出辅助类型，`Write` 累计 `n` 并记录第一个错误。
  - `Fprint` / `Fprintf` 公开 GoDoc 补充错误语义与停止语义说明。
- `color_test.go`（修改）：新增 `failWriter` 错误注入器与 `TestColor_Fprint_WriteError`、`TestColor_Fprintf_WriteError`（覆盖前缀/正文/复位三处出错 + 禁用正文出错）。

`go.mod`、`go.sum` 无变更。

## 逐项核对结论

### 1. 前缀、正文、复位逐段写入（顺序与内容不变）

通过。

`Fprint`/`Fprintf` 将底层 `w` 包进 `countingWriter{cw.w = w}` 后按序执行：

1. `c.SetWriter(cw)`：颜色启用时向 `cw` 写前缀 `c.format()`（与修复前一致）；颜色禁用时早退，不写字节。
2. `fmt.Fprint(cw, a...)` / `fmt.Fprintf(cw, format, a...)`：写正文，目标 writer 为透明代理 `cw`，格式化内容与语义不变。
3. `c.UnsetWriter(cw)`：颜色启用时向 `cw` 写复位序列 `\x1b[0m`（`UnsetWriter` 内部 `fmt.Fprintf(w, "%s[%dm", escape, Reset)`，`Reset==0`），与修复前 `defer c.UnsetWriter(w)` 写出的复位序列一致。

三段实际写入 `cw.w`（即原 `w`）的字节与顺序和修复前完全一致，不改变输出内容。

### 2. 传播三者中的第一个写入错误

通过。

`countingWriter.Write` 每次调用底层 `cw.w.Write(p)` 后：

```go
n, err := cw.w.Write(p)
cw.n += n
if err != nil && cw.err == nil {
    cw.err = err
}
return n, err
```

`cw.err` 只在 `cw.err == nil` 时被赋值，因此三段中**第一个**出现的错误被保留，后续错误不会覆盖它。`Fprint`/`Fprintf` 最终返回 `cw.err`，即前缀/正文/复位三者中第一个写入错误（禁用路径则等价于正文错误）。

### 3. 返回的 n 包含该次局部（部分）写入的累计字节

通过。

`cw.n` 在每次 `Write` 后累加底层返回的 `n`（含失败那次返回的部分字节数），故 `n` = 出错前各段成功字节 + 失败段的部分字节。例如前缀失败 `failN=2` 时 `n==2`；正文失败 `failN=3` 时 `n==len(前缀)+3`；复位失败 `failN=1` 时 `n==len(前缀)+len(正文)+1`。与 `io.Writer` 契约一致。

### 4. 出错后立即停止，不再写后续片段

通过。

正文写在前置于 `if cw.err == nil`，复位写在 `if cw.err == nil`：

- 前缀错：`cw.err != nil` → 跳过正文与复位，仅 1 次 Write。
- 正文错：跳过复位，共 2 次 Write。
- 复位错：三段都已写，共 3 次 Write。

`failWriter` 的 `writes` 计数断言了上述停止点。

### 5. 颜色禁用路径正文错误同样传播

通过。

禁用时 `SetWriter` 早退（`cw.err==nil`）→ 正文 `fmt.Fprint/Fprintf(cw, ...)` 执行并可能置 `cw.err` → 复位早退/被门控跳过。返回 `cw.err` 即正文错误，`cw.n` 只累计正文部分字节。与测试「disabled body error propagates」一致。

### 6. 新增错误注入测试覆盖 Fprint/Fprintf 前缀/正文/复位三处出错

通过。

`TestColor_Fprint_WriteError`、`TestColor_Fprintf_WriteError` 各含 4 个子用例：

- 前缀错：`failOn=1, failN=2` → 断言 `err==errPrefix`、`n==2`、`writes==1`、`buf==前缀[:2]`。
- 正文错：`failOn=2, failN=3` → 断言 `err==errBody`、`n==len(前缀)+3`、`writes==2`、`buf==前缀+正文[:3]`。
- 复位错：`failOn=3, failN=1` → 断言 `err==errReset`、`n==len(前缀)+len(正文)+1`、`writes==3`、`buf==前缀+正文+复位[:1]`。
- 禁用正文错：`failOn=1, failN=3` → 断言 `err==errBody`、`n==3`、`writes==1`、`buf==正文[:3]`。

两方法均覆盖前缀/正文/复位三处出错场景与禁用路径，断言同时校验错误、累计字节数、Write 次数与写出内容。

### 7. 既有成功路径字节计数测试无回归

通过。

`TestColor_Fprint_BytesCount`（4 子用例）与 `TestColor_Fprintf_BytesCount`（5 子用例）保留且全部通过，未改动其断言；成功路径 `n` 仍等于 `len(want)`（前缀+正文+复位），禁用路径只计正文。

### 8. 低阶公开方法签名与模块依赖未变

通过。

- `Fprint(w io.Writer, a ...interface{}) (n int, err error)`、`Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` 签名未变。
- `SetWriter(w io.Writer) *Color`、`UnsetWriter(w io.Writer)` 签名未变。
- 新增 `countingWriter` 及 `Write` 方法为未导出，不构成公开 API 变更。
- `go.mod`、`go.sum` 与基线 SHA-256 一致（`go.mod`=`e533940b…`、`go.sum`=`0464c362…`），未改依赖。

### 9. 变更范围仅限允许文件

通过。

实际改动仅 `color.go`（写入方法 + 公开 GoDoc + 未导出辅助类型）与 `color_test.go`（新增错误注入测试 + `errors`/`unicode/utf8` 标准库 import）。`doc.go`、`README.md`、`color_windows.go`、`go.mod`、`go.sum`、`.github/**` 均未改动。`git status` 中其余条目为 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 等运行器/产物目录，不属于代码变更。

## 结论

规则审查通过：`Fprint`/`Fprintf` 逐段写入前缀、正文、复位，传播三者中第一个写入错误，返回的 `n` 含该次部分写入的累计字节，出错后立即停止不再写后续片段，禁用路径正文错误同样传播；新增错误注入测试完整覆盖两方法三处出错场景；既有字节计数测试无回归，低阶公开签名与模块依赖未变，变更范围符合计划。
