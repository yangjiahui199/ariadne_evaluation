# rule_review 报告（本地 review，attempt 0004）

- 阶段：rule_review（对 Color.Fprint / Color.Fprintf『第一个写入错误即停止并返回累计字节』错误传播实现及其测试的完整本地 review）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`，entry_count=10）
- 当前 source 快照：`61adcc4679fee44d40ba7b43e45e693be21133603e52f8071677ae055bfcffb4`
- 当前 test 快照：`153c8057f84033e105a7957fc25ab947cef58c86d39dd191f1dfd3d88917ad97`
- 当前 review 快照：`7d6e7d3a5e13162a73746b01d0b21654453c6d7d9d6ce658e2ecacd25e153ea9`
- 快照生成时间：`2026-12-05T08:04:30Z`
- 本轮结论：**规则 review 通过（无规则违规）**。

> 说明：attempt 0001~0003 是『字节计数』阶段的 review/UT（Fprint/Fprintf 成功 n 计入 ANSI 前缀与复位），其实现采用无条件 `defer c.UnsetWriter`、`countingWriter` 仅含 `n` 字段，对应 source_snapshot=`6528ee7b…` / `64137481…`。本轮为第三个 task『按第一个写入错误停止并返回累计字节』：`countingWriter` 新增 `err` 字段、`Fprint`/`Fprintf` 移除无条件 defer 改为按片段检查错误并提前返回。当前代码 source_snapshot=`61adcc46…` 为最新版本，本 attempt 0004 按其重新 review。

## 1. 变更文件与范围核对（通过）

`git status --short` 与 review manifest（10 个文件）对比基线：

- 业务文件改动仅 `color.go`（`c62ae0b2…` → `892b2b54…`）与 `color_test.go`（`c3392ebf…` → `e706f0cc…`），二者均在计划 `allowed_change_files` = {color.go, color_test.go, doc.go, README.md} 内。
- 禁止/受保护文件 `go.mod`、`go.sum`、`color_windows.go`、`doc.go`、`README.md`、`LICENSE.md`、`.github/**` 的 sha256 与基线完全一致，未改动；`go.mod`/`go.sum` 未变 → 无新增模块依赖。
- review manifest entry_count=10 与基线一致，未出现任何新增/删除业务文件；`.git`、`artifacts`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data` 已按 scope.json 排除。

## 2. 公开方法签名与依赖核对（通过）

- `Fprint(w io.Writer, a ...interface{}) (n int, err error)`、`Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` 签名未变。
- 低阶公开方法 `SetWriter`、`UnsetWriter`、`Set`、`Unset` 签名未变，且仍不返回错误（既有行为保持）。
- `countingWriter` 为新增**未导出**类型（本次新增 `err error` 字段），不构成公开 API 变更。
- `color.go` 未新增 import（仍为 fmt/io/os/strconv/strings/sync 与既有 go-colorable、go-isatty）；`color_test.go` 新增 `errors` import（标准库，非模块依赖）。无新增模块依赖。

## 3. countingWriter 错误记录实现核对（通过）

```go
type countingWriter struct {
	io.Writer
	n   int
	err error
}

func (cw *countingWriter) Write(p []byte) (int, error) {
	if cw.err != nil {
		return 0, cw.err
	}
	n, err := cw.Writer.Write(p)
	cw.n += n
	if err != nil {
		cw.err = err
	}
	return n, err
}
```

- `n` 始终累加底层 `Write` 实际返回的字节数（含部分写入），按字节（len）而非 rune。
- `err` 记录**第一个**写入错误：仅在 `cw.err == nil` 且底层返回非 nil 错误时写入，之后不再覆盖 → 保证“首个错误”不被后续片段覆盖。
- 出错后再有写入请求直接返回 `(0, cw.err)` 拒绝，作为“错误后不再写”的兜底；`Fprint`/`Fprintf` 的显式提前返回是主路径保障。
- 返回 `(n, err)` 保持 `io.Writer` 语义：错误那次的部分写入 `n` 既被计入 `cw.n` 也被返回给 `fmt`，`fmt` 会因此停止并返回该错误（与 `countingWriter` 内部状态一致）。

## 4. Fprint 错误传播核对（通过，AC-10~AC-12、REQ-5）

```go
func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error) {
	cw := &countingWriter{Writer: w}
	c.SetWriter(cw)              // 前缀
	if cw.err != nil {
		return cw.n, cw.err       // 前缀失败：只传播，不写正文/复位
	}
	fmt.Fprint(cw, a...)         // 正文
	if cw.err != nil {
		return cw.n, cw.err       // 正文失败：不写复位
	}
	c.UnsetWriter(cw)            // 复位
	return cw.n, cw.err
}
```

- 前缀错误：`SetWriter(cw)` 经 `fmt.Fprint(cw, c.format())` 写入，若失败则 `cw.err` 被记录、`cw.n` 含前缀部分字节，立即返回 → 不写正文与复位。满足 AC-10。
- 正文错误：前缀成功、`fmt.Fprint(cw, a...)` 失败 → `cw.n` 含前缀+正文部分字节，返回 → 不写复位。满足 AC-11。
- 复位错误：前缀+正文成功、`UnsetWriter(cw)` 失败 → `cw.err` 被记录（`UnsetWriter` 本身不返回错误，错误经 `cw` 捕获）、`cw.n` 含前缀+正文+复位部分字节。满足 AC-12。
- 成功路径：三段全成功后 `cw.err == nil`，返回 `cw.n`（前缀+正文+复位总字节）。禁用颜色时 `SetWriter`/`UnsetWriter` 直接返回，仅正文计入。

## 5. Fprintf 错误传播核对（通过，AC-13~AC-15、REQ-5）

`Fprintf` 与 `Fprint` 结构完全一致（仅正文片段为 `fmt.Fprintf(cw, format, a...)`，`cw.err` 为空时对 `cw` 直接格式化；`countingWriter` 未实现 `WriteString`，`fmt` 走通用 `Write` 路径，字节输出与错误捕获语义一致）。前缀/正文/复位三片段的首个错误传播、n 含部分字节、错误后不再写后续片段的规则同 §4，满足 AC-13~AC-15。

## 6. 测试用例核对（通过）

新增两个错误传播测试，使用**按累计字节而非 Write 调用次数**判定失败点的 `failingWriter`（内部 `bytes.Buffer` 记录实收字节），规避 `fmt` 分块写入差异，具确定性：

- `TestColor_Fprint_ErrorPropagation`（显式 `NoColor=false` + `t.Cleanup` 还原）：
  - prefix error（failAfter=2）：err==errWriteFail、n==2、实收 `"\x1b["`，不含正文与复位（AC-10）。
  - body error（failAfter=6）：err==errWriteFail、n==6、实收 `"\x1b[31mh"`，不含复位（AC-11）。
  - reset error（failAfter=9）：err==errWriteFail、n==9、实收 `"\x1b[31mhi\x1b["`（AC-12）。
- `TestColor_Fprintf_ErrorPropagation`：与上表完全对称，覆盖 AC-13~AC-15。

字节数核算：前缀 `"\x1b[31m"`=5、正文 `"hi"`=2、复位 `"\x1b[0m"`=4；failAfter=2 截断前缀 2 字节、=6 截断到正文首字节（5+1）、=9 截断复位 2 字节（5+2+2），与各用例期望一致。测试通过 `err != errWriteFail` 断言错误身份，通过 `n` 与 `buf.String()` 断言累计字节与“错误后不再写后续片段”。

`failingWriter.Write` 在单次调用跨越阈值时返回 `(limit, errWriteFail)`（部分写入+错误同次返回），正确覆盖“n 含出错那次局部写入的 n”这一要求。

## 7. 已知限制（非阻塞说明）

`countingWriter` 依赖 `io.Writer` 契约（短写必须返回非 nil 错误）。对违反契约的写入器（返回 `n < len(p)` 且 `err == nil`），`fmt` 会合成 `io.ErrShortWrite`，但新实现忽略 `fmt.Fprint`/`fmt.Fprintf` 自身返回值、只依据 `cw.err`（此时为 nil）判断，可能吞掉该合成错误并继续写复位。这是极端非规范写入器场景，与 REQ-5 所述的“写入返回错误”（Write 返回非 nil 错误）正交，测试与常规调用方（包括本项目 `colorable`）均不受影响，不构成规则违规。

## 结论

rule_review **通过**。变更（countingWriter 新增 err 字段 + Fprint/Fprintf 按片段错误检查与提前返回 + 两个错误传播测试）均在允许范围内，无规则违规；未改模块依赖与低阶公开方法签名，正文/格式化内容与写入顺序保持不变，首个写入错误传播、n 含部分字节、错误后不再写后续片段三条语义均已正确实现并被测试覆盖。
