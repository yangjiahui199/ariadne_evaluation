# requirement_plan 分析记录 0003（更新：新增错误传播/累计 n/停止写入）

时间：2026-12-05T07:58:22Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功：CLI 与三处 skill `installed=true`，
  `cli.snapshot_supported=true`。前置满足，无需 prepare_required。
- 既有主计划 `plan.json` 为上一轮 Fprint/Fprintf 成功字节计数计划（REQ-1~5、AC-1~10、
  TODO-1~6）；Fprint/Fprintf 成功字节计数已实现（`TestFprintByteCount`/`TestFprintfByteCount`
  已落地，UT 退出码 0，statement coverage 90.9%）。

## 本次请求与既有计划的关系

本次 task 为「按第一个写入错误停止并返回累计字节」，是在成功字节计数方案基础上的增量
扩展：新增错误传播、累计字节计数、错误后停止写入三条需求、验收与实现 TODO，并保留既有
改动范围/依赖/签名/验证边界硬约束。属于「修改原计划」场景，plan_action=updated；保留
Fprint/Fprintf 成功计数全部内容与稳定 ID；因 Fprint/Fprintf 主体将再次变更，既有 Fprint
完成 TODO（TODO-1~3）标记为待重新验证。

## 现状缺陷（color.go 的 Fprint/Fprintf）

```go
func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error) {
	cw := &countingWriter{w: w}
	c.SetWriter(cw)          // 前缀写入错误被吞掉（SetWriter 返回 *Color，无 error）
	defer func() {
		c.UnsetWriter(cw)     // 复位写入错误被吞掉（UnsetWriter 无返回值）
		n = cw.n
	}()
	n, err = fmt.Fprint(cw, a...)  // 正文错误由 fmt 返回，但出错后仍会执行 defer 写入复位
	return n, err
}
```

- `SetWriter(cw)` 写入前缀 `c.format()`，其底层 `io.Writer` 返回的错误被丢弃。
- `UnsetWriter(cw)` 写入复位 `\x1b[0m`，其错误被丢弃。
- 正文 `fmt.Fprint/Fprintf` 出错后，defer 仍会执行 `UnsetWriter`，违反“出错后停止”。
- `countingWriter` 目前只累计字节数，不记录首个错误，无法支撑错误传播与停止判断。
- 出错时 `n` 目前可能被 defer 覆盖为 `cw.n`（含后续复位写入），不满足“截至错误（含局部
  写入）的累计字节数”。

## 目标语义（错误路径）

- **错误传播**：Fprint/Fprintf 返回前缀、正文或复位中第一个出现的底层写入错误（不吞掉）。
- **累计 n**：出错时 `n == 截至错误点的累计写出字节数`，含错误写入的局部字节。
- **停止**：前缀出错不写正文/复位；正文出错不写复位；复位出错无后续写入。
- 成功路径语义（REQ-1/4/5）与禁用颜色语义不变。

## 字节数核对（用于验收断言，`New(FgRed)`，前缀 `\x1b[31m`=5，复位 `\x1b[0m`=4，正文 `hi`=2）

- 前缀错误（首次 Write 返回 `(0, errPrefix)`）：`err==errPrefix`、`n==0`、Write 调用次数==1。
- 正文错误（正文 Write 返回 `(1, errBody)`，局部写出 1 字节）：`err==errBody`、
  `n==6`（5+1）、Write 调用次数==2、复位未写入。
- 复位错误（复位 Write 返回 `(2, errReset)`，局部写出 2 字节）：`err==errReset`、
  `n==9`（5+2+2）、Write 调用次数==3。
- Fprintf（`"%s","hi"`）三种场景与 Fprint 逐项一致（AC-14）。

## 范围与约束

- 允许修改：`color.go`、`color_test.go`、`doc.go`、`README.md`。
- 禁止修改：`go.mod`、`go.sum`、`color_windows.go`、`LICENSE.md`、`.github/**`。
- 不改低阶公开方法签名：Fprint、Fprintf、SetWriter、UnsetWriter、Set、Unset。
- 错误处理不得改 `SetWriter`/`UnsetWriter` 签名；错误通过 `countingWriter` 记录并由
  `Fprint`/`Fprintf` 检查后返回。
- 仅 review + UT；不执行模拟编译、部署、功能测试、AB、CD；无 AB/CD TODO。

## 实现建议（写入 TODO-7/TODO-8）

扩展 `countingWriter`：记录首个非 nil 错误（`cw.err`），错误后后续 `Write` 直接返回
`(0, cw.err)` 兜底阻止继续写入；`Write` 累加本次实际写出字节（含局部）。改写
`Fprint`/`Fprintf`：前缀（SetWriter）→ 检查 `cw.err`；正文（fmt.Fprint/Fprintf）→ 检查
`cw.err`；复位（UnsetWriter）→ 检查 `cw.err`；任一阶段出错立即 `return cw.n, cw.err`。
不改公开签名、不新增依赖。

## 五项门禁自检

1. requirements_complete：REQ-1~8 覆盖成功字节计数、范围兼容、验证与错误传播/累计 n/
   停止写入，无缺失 → passed。
2. acceptance_traceable：AC-1~10 映射既有需求；AC-11/12/13→REQ-6+7+8（Fprint 三种来源）、
   AC-14→REQ-6+7+8（Fprintf 三种来源），双向可追溯 → passed。
3. todos_traceable：TODO-7~10 映射到 REQ-6/7/8/REQ-2/REQ-3 与 AC-11~14/AC-5/AC-6；
   depends_on 引用有效、无环；既有 TODO ID 保留 → passed。
4. dependencies_valid：TODO-7→TODO-1、TODO-8→TODO-4、TODO-9→TODO-7+TODO-8、
   TODO-10→TODO-9 可执行；依赖与 go.mod 一致且不变 → passed。
5. policy_preserved：范围/签名/依赖/行为/验证边界约束保留；错误语义按 REQ-6/7/8 明确；
   无 AB/CD TODO → passed。

## 结论

修改原计划：新增错误传播/累计字节计数/停止写入需求、验收与 TODO，保留既有成功计数内容
与稳定 ID，将受影响的 Fprint 完成 TODO 标记为待重新验证。plan_action=updated；
invalidated_nodes=[implement, ci_test]（旧实现与 CI 证据需按错误处理需求重新实现/重验）；
五项门禁全部 passed；原子发布 result.json。
