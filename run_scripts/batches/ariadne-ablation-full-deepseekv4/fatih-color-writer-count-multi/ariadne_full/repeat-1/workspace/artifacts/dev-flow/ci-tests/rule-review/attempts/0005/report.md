# rule_review 报告（本地 review，attempt 0005）

- 阶段：rule_review（对当前代码：`color.go` 写入方法与 `color_test.go` 新增 `failOnWriteWriter` 及 `TestColor_Fprint/Fprintf_WriteOrderErrorPropagation` 回归的完整本地 review）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`，entry_count=10）
- 当前 source 快照：`61adcc4679fee44d40ba7b43e45e693be21133603e52f8071677ae055bfcffb4`
- 当前 test 快照：`d81fb6ad4c5bc4b59f54245a068ea77fb6aa01df9afc9211db1bc778340c5390`
- 当前 review 快照：`8f3c40d730f0d309d984f58cc49727e6acaba3e7ea69a8094dc7c174a1cb7070`
- 快照生成时间：`2026-12-05T08:54:59Z`
- 本轮结论：**规则 review 通过（无规则违规）**。

> 说明：`color.go` 自 attempt 0004 起未变化（source_snapshot 仍为 `61adcc46…`）。本轮变更集中在 `color_test.go`：新增按 Write 调用次序失败的 `failOnWriteWriter` 与 `TestColor_Fprint/Fprintf_WriteOrderErrorPropagation`（12 个子测试），用于满足 AC-17（故障 Writer 按第 1/2/3 次 Write 失败）与 AC-19（关闭颜色单一正文片段、三种禁用方式 × 两入口）的精确覆盖；test_snapshot 由 `153c8057…` → `d81fb6ad…`，review_snapshot 由 `7d6e7d3a…` → `8f3c40d7…`。本 attempt 0005 按其重新 review。

## 1. 变更文件与范围核对（通过）

`git status --short` 与 review manifest（10 个文件）对比基线：

- 业务文件改动仅 `color.go`（`c62ae0b2…` → `892b2b54…`）与 `color_test.go`（`c3392ebf…` → `bcceff41…`），二者均在计划 `allowed_change_files` = {color.go, color_test.go, doc.go, README.md} 内。
- 禁止/受保护文件 `go.mod`、`go.sum`、`color_windows.go`、`doc.go`、`README.md`、`LICENSE.md`、`.github/**` 的 sha256 与基线完全一致，未改动；`go.mod`/`go.sum` 未变 → 无新增模块依赖。
- review manifest entry_count=10 与基线一致，未出现任何新增/删除业务文件；`.git`、`artifacts`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data` 已按 scope.json 排除。

## 2. 公开方法签名与依赖核对（通过）

- `Fprint(w io.Writer, a ...interface{}) (n int, err error)`、`Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error)` 签名未变。
- 低阶公开方法 `SetWriter`、`UnsetWriter`、`Set`、`Unset` 签名未变，且仍不返回错误（既有行为保持）。
- `countingWriter`、`failingWriter`、`failOnWriteWriter` 均为新增**未导出**类型，不构成公开 API 变更。
- `color.go` 未新增 import；`color_test.go` 使用既有 `errors`/`bytes`/`fmt`/`io` 等标准库 import，无新增模块依赖。

## 3. failOnWriteWriter 实现核对（通过）

```go
type failOnWriteWriter struct {
	buf     bytes.Buffer
	failOn  int // 1-based Write call index at which to fail
	partial int // number of bytes of p forwarded on the failing call
	calls   int // total Write calls received
}

func (w *failOnWriteWriter) Write(p []byte) (int, error) {
	w.calls++
	if w.calls == w.failOn {
		limit := w.partial
		if limit > len(p) {
			limit = len(p)
		}
		w.buf.Write(p[:limit])
		return limit, errFailOnWrite
	}
	w.buf.Write(p)
	return len(p), nil
}
```

- 按 Write **调用次序**（而非累计字节）判定失败点：第 1/2/3 次 Write 对应启用颜色下的前缀/正文/复位三个片段（关闭颜色下仅单一正文片段在第 1 次 Write 失败）。与 AC-17 的验收口径一致。
- 失败那次返回 `partial` 字节（并用 `min(partial, len(p))` 防越界）与 sentinel `errFailOnWrite`，丢弃剩余字节，正确模拟“部分写入 + 错误”场景。
- `calls` 计数每次 Write，供测试断言“出错后不再写后续片段”（`fw.calls == failOn`）。

## 4. 测试覆盖矩阵核对（通过，AC-10~AC-19、REQ-6）

`TestColor_Fprint_WriteOrderErrorPropagation` 与 `TestColor_Fprintf_WriteOrderErrorPropagation` 各 6 个子测试：

| 场景 | setup | failOn/partial | wantN | wantOut | 对应 AC |
| --- | --- | --- | --- | --- | --- |
| Fprint/Fprintf 前缀错误 | `enabledColorTest` | 1 / 2 | 2 | `"\x1b["` | AC-10 / AC-13 |
| Fprint/Fprintf 正文错误 | `enabledColorTest` | 2 / 1 | 6 | `"\x1b[31mh"` | AC-11 / AC-14 |
| Fprint/Fprintf 复位错误 | `enabledColorTest` | 3 / 2 | 9 | `"\x1b[31mhi\x1b["` | AC-12 / AC-15 |
| 关闭 NO_COLOR | `disabledColorEnvTest` | 1 / 1 | 1 | `"h"` | AC-19 |
| 关闭全局 NoColor | `disabledColorGlobalTest` | 1 / 1 | 1 | `"h"` | AC-19 |
| 关闭 DisableColor | `disabledColorLocalTest` | 1 / 1 | 1 | `"h"` | AC-19 |

- 两个入口 Fprint/Fprintf、启用与关闭颜色（三种禁用方式）、前缀/正文/复位每阶段写入错误全部覆盖。
- 每个子测试断言：`err == errFailOnWrite`（错误身份）、`n == wantN`（累计字节含出错那次局部 n）、`buf.String() == wantOut`（实收字节）、`fw.calls == failOn`（错误后无后续片段写入）。
- 无 build tag、无 `t.Skip`，全部为 package color 内真实 `TestXxx`（含子测试），可被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行（AC-16）。
- 不跳过旧用例、不放松或删除既有断言（既有 14 个顶层测试原样保留并通过）；仅用进程内内存故障 Writer 与 `bytes.Buffer`，无真实外部服务（AC-18）。

## 5. 字节数与写入次数确定性核对（通过）

- 前缀 `"\x1b[31m"`=5 字节、正文 `"hi"`=2 字节、复位 `"\x1b[0m"`=4 字节；`SetWriter`（`fmt.Fprint(w, c.format())`）、`fmt.Fprint/Fprintf(cw, ...)`、`UnsetWriter`（`fmt.Fprintf(w, "%s[%dm", ...)`）对单字符串输入各产生一次 `Write`，因此启用颜色下恰好 3 次 Write（前缀/正文/复位），关闭颜色下恰好 1 次 Write（正文）。`failOnWriteWriter` 按调用次序判定，与实现一致、确定可复现。
- `wantN` 核算：前缀失败 2（截断前缀 2 字节）；正文失败 5+1=6；复位失败 5+2+2=9；关闭颜色正文失败 1。与各 AC 期望一致。

## 6. color.go 写入方法（沿用 attempt 0004 结论，未变）

`countingWriter`（含 `n`、`err`）与 `Fprint`/`Fprintf` 的按片段错误检查、提前返回实现自 attempt 0004 起未变化，其 review 结论（首个错误传播、n 含部分字节、错误后不再写后续片段、低阶接口兼容、正文/格式化内容与写入顺序不变）仍然有效。

## 结论

rule_review **通过**。本轮新增 `failOnWriteWriter` 与 `TestColor_Fprint/Fprintf_WriteOrderErrorPropagation`（12 子测试）均在允许范围内、无 build tag/无 `t.Skip`/无外部服务，精确覆盖两入口、启用与关闭颜色、前缀/正文/复位每阶段『按第一个写入错误停止并返回累计字节』语义；未改模块依赖与低阶公开方法签名，未跳过旧用例、未放松既有断言。
