# rule_review 报告（本地 review，attempt 0003）

- 阶段：rule_review（对 Fprint + Fprintf 字节计数修复的累计实际变更的完整本地 review）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`，entry_count=10）
- 当前 source 快照：`64137481ac669140af2be09a5febb5a5e192b2241409cc4866cb31be4c1db998`
- 当前 test 快照：`2c9ec84910cb31aa339ac22003ce8a3fadae8a05de6b345d61658ee65d59e7f3`
- 当前 review 快照：`0d255d1e4013d238021a6d92cd6c3ca1c23744fe5d7097db94caaec0d3b9887c`
- 本轮结论：**规则 review 通过（无规则违规）**。

> 说明：attempt 0001/0002 是在 Fprintf 变更落地之前针对仅含 Fprint 变更的快照（source=`6528ee7b…`）所做的 review/UT，其 coverage 显示 `Fprintf` 为 0.0%（未覆盖）。本 attempt 0003 对 Fprint + Fprintf 累计变更的当前代码（source=`64137481…`）重新 review，并把 Fprintf 字节计数纳入验证范围。

## 1. 变更文件与范围核对（通过）

`git status --short` 与 review manifest（10 个文件）对比基线：

- 业务文件改动仅 `color.go` 与 `color_test.go`，二者均在计划 `allowed_change_files` = {color.go, color_test.go, doc.go, README.md} 内。
- 禁止/受保护文件 `go.mod`、`go.sum`、`color_windows.go`、`LICENSE.md`、`.github/**` 的 sha256 与基线完全一致，未改动。
- `doc.go`、`README.md` 未改动（属于允许但非必需）。
- review manifest 未出现任何新增/删除业务文件；`.git`、`artifacts`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data` 已按 scope.json 排除。

## 2. 公开方法签名与依赖核对（通过）

- `Fprint(w io.Writer, a ...interface{}) (n int, err error)`、`Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` 签名未变。
- 低阶公开方法 `SetWriter`、`UnsetWriter`、`Set`、`Unset` 签名未变。
- `countingWriter` 为新增的**未导出**类型，不构成公开 API 变更。
- `go.mod`/`go.sum` 未变；`color.go` 未新增 import（仍为 fmt/io/os/strconv/strings/sync 与既有的 go-colorable、go-isatty）。无新增模块依赖。

## 3. countingWriter 实现核对（通过）

```go
type countingWriter struct {
	io.Writer
	n int
}

func (cw *countingWriter) Write(p []byte) (int, error) {
	n, err := cw.Writer.Write(p)
	cw.n += n
	return n, err
}
```

- 包裹底层 `io.Writer`，`Write` 累加底层 `Write` 实际返回的字节数 `n`（按 `len` 字节、非 rune），并原样返回 `(n, err)`，不改写内容与错误。
- 由于 `countingWriter` 仅嵌入 `io.Writer` 接口、未实现 `WriteString`，`fmt.Fprint`/`fmt.Fprintf` 走通用 `Write` 路径，字节输出与原 `w` 直写完全一致，字节计数准确。

## 4. Fprint 字节计数核对（通过，AC-1~AC-4）

```go
func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error) {
	cw := &countingWriter{Writer: w}
	c.SetWriter(cw)
	defer func() {
		c.UnsetWriter(cw)
		n = cw.n
	}()
	return fmt.Fprint(cw, a...)
}
```

- 启用颜色：`SetWriter(cw)` 写入前缀 `c.format()`（计入），`fmt.Fprint(cw, a...)` 写入正文（计入），defer 中 `UnsetWriter(cw)` 写入复位 `"\x1b[0m"`（计入），随后 `n = cw.n` = 前缀+正文+复位真实字节。
- 禁用颜色（`isNoColorSet()` 为 true）：`SetWriter`/`UnsetWriter` 均提前返回不写入，`cw.n` 仅累计正文，`n` = 正文字节。
- 复用的 `UnsetWriter` 恒写通用复位 `"\x1b[0m"`（4 字节），与基线行为一致（基线同样 defer `UnsetWriter(w)`）。

## 5. Fprintf 字节计数核对（通过，AC-7~AC-9）

```go
func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error) {
	cw := &countingWriter{Writer: w}
	c.SetWriter(cw)
	defer func() {
		c.UnsetWriter(cw)
		n = cw.n
	}()
	return fmt.Fprintf(cw, format, a...)
}
```

- 复用 `countingWriter`，`fmt.Fprintf(cw, format, a...)` 完整生成格式化内容（不截断、不改变），前缀与复位分别经 `SetWriter`/`UnsetWriter` 写入并计入。
- 字节计数按 `len`（Write 返回的字节数）而非 rune 数：UTF-8 多字节内容按其实际 UTF-8 编码字节计入。
- 错误返回语义保持：`err` 仍来自 `fmt.Fprintf`；成功路径上 `n` 等于底层 Writer 实际收到的总字节数，与 REQ-4 一致。

## 6. 测试用例核对（通过）

- `TestColor_Fprint_ByteCount`：启用单属性（n==11）、启用多属性（n==13，前缀 `"\x1b[31;1m"`）、禁用 NO_COLOR/全局 NoColor/DisableColor（均 n==2），并断言缓冲区内容。
- `TestColor_Fprintf_ByteCount`：启用含格式化动词 `"%s:%d"`（n==14）、启用 UTF-8 多字节 `"你好"`（n==15，按 6 字节非 2 rune）、禁用 NO_COLOR/全局 NoColor/DisableColor（均 n==5），并断言格式化内容完整保留。
- 字节数核算：`"\x1b[31m"`=5、`"hi"`=2、`"\x1b[0m"`=4 → 11；`"\x1b[31;1m"`=7 → 7+2+4=13；`"abc:7"`=5 → 5+5+4=14；`"你好"`=6 → 5+6+4=15；禁用时 `"abc:7"`=5。全部与用例期望一致。
- 测试具确定性：启用场景显式设 `NoColor=false` 并在 `t.Cleanup` 还原，禁用场景使用 `t.Setenv` 或 `DisableColor`。

## 结论

rule_review **通过**。累计变更（countingWriter + Fprint + Fprintf + 两个字节计数测试）均在允许范围内，无规则违规；未改模块依赖与低阶公开方法签名，正文/格式化内容、写入顺序与错误返回语义保持不变。
