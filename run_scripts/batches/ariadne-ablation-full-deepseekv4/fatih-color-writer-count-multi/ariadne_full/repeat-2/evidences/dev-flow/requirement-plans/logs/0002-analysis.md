# requirement_plan 分析记录 0002（更新：新增 Fprintf）

时间：2026-12-05T07:28:39Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功：CLI 与三处 skill `installed=true`，
  `cli.snapshot_supported=true`。前置满足，无需 prepare_required。
- 既有主计划 `plan.json` 为上一轮 Fprint 计划（REQ-1/2/3、AC-1~6、TODO-1~3），
  Fprint 已实现并通过 review+UT（`TestFprintByteCount` 已落地，UT 退出码 0）。

## 本次请求与既有计划的关系

本次 task 为「让 Fprintf 遵循相同计数」，是在 Fprint 方案基础上的增量扩展：
新增 Fprintf 的字节计数需求、验收与实现 TODO，并固化改动范围/依赖/签名/验证边界
硬约束。属于「修改原计划」场景，plan_action=updated；保留 Fprint 全部内容与稳定 ID。

## 现状缺陷（color.go 的 Fprintf）

```go
func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error) {
	c.SetWriter(w)
	defer c.UnsetWriter(w)

	return fmt.Fprintf(w, format, a...)
}
```

- `SetWriter(w)` 在启用颜色时写入前缀 `c.format()`，字节数被丢弃。
- `UnsetWriter(w)` 在启用颜色时写入复位 `\x1b[0m`，字节数被丢弃。
- `return fmt.Fprintf(w, format, a...)` 只返回格式化正文字节数。
- 禁用颜色时 `SetWriter`/`UnsetWriter` 不写入，n 恰等于格式化正文字节数（需保持）。
- Fprint 已用 `countingWriter` 修复；Fprintf 复用同一思路即可。

## 目标语义（Fprintf）

- 启用颜色：`n == len(前缀) + len(格式化正文) + len(复位)`。
- 禁用颜色：`n == len(格式化正文)`，不含任何 ANSI 前缀或复位字节。
- 复杂格式与 UTF-8 多字节按真实字节计数，非 rune 数；格式化正文与 `fmt.Fprintf` 逐字节一致。

## 字节数核对（用于验收断言）

- 前缀 `\x1b[31m` = 5 字节；复位 `\x1b[0m` = 4 字节。
- `Fprintf(w, "%s", "hi")` → 正文 2 字节 → 启用 `n=11`。
- `Fprintf(w, "%s=%d", "hi", 42)` → 正文 `hi=42` 5 字节 → 启用 `n=14`。
- `Fprintf(w, "%s", "你好")` → 正文 UTF-8 6 字节（2 rune）→ 启用 `n=15`（按字节而非 rune）。
- 禁用 → `n = len(格式化正文)`：`"hi"`→2，`"你好"`→6。

说明：Fprintf 同样通过 `SetWriter`/`UnsetWriter` 写入复位 `\x1b[0m`（4 字节），
与 `unformat()` 的按属性复位不同；验收按实际写入的 `\x1b[0m` 计算。

## 范围与约束

- 允许修改：`color.go`、`color_test.go`、`doc.go`、`README.md`。
- 禁止修改：`go.mod`、`go.sum`、`color_windows.go`、`LICENSE.md`、`.github/**`。
- 不改低阶公开方法签名：Fprint、Fprintf、SetWriter、UnsetWriter、Set、Unset。
- 保持格式化正文内容、格式化语义、写入顺序与错误返回语义不变。
- 仅 review + UT；不执行模拟编译、部署、功能测试、AB、CD；无 AB/CD TODO。

## 实现建议（写入 TODO-4）

复用已有 `countingWriter` 包裹传入 `w`，继续调用 `SetWriter`/`UnsetWriter` 与
`fmt.Fprintf`，在 defer 中于复位写入后返回 `cw.n`。不改公开签名、不新增依赖。

## 五项门禁自检

1. requirements_complete：REQ-1（Fprint，已实现）、REQ-4（Fprintf 启用/禁用）、
   REQ-5（复杂格式与 UTF-8 按字节计数且格式化语义不变）、REQ-2（范围/兼容，含
   Fprint/Fprintf 签名）、REQ-3（review+UT，禁止编译/部署/功能/AB/CD）→ passed。
2. acceptance_traceable：AC-1~4→REQ-1、AC-5→REQ-2、AC-6→REQ-3、AC-7→REQ-4、
   AC-8→REQ-4+REQ-5、AC-9→REQ-5、AC-10→REQ-4+REQ-5，双向可追溯 → passed。
3. todos_traceable：TODO-1~3（Fprint，done）与 TODO-4~6（Fprintf，pending）均映射到
   requirement/acceptance；depends_on 引用有效、无环 → passed。
4. dependencies_valid：TODO-4→TODO-5→TODO-6 可执行；依赖与 go.mod 一致且不变 → passed。
5. policy_preserved：范围/签名/依赖/格式化语义/验证边界约束保留；无 AB/CD TODO → passed。

## 结论

修改原计划：新增 Fprintf 需求/验收/TODO，保留 Fprint 全部内容与稳定 ID，将已完成
Fprint TODO 标记为 done。plan_action=updated；invalidated_nodes=[implement, ci_test]
（旧实现与 CI 证据需按 Fprintf 重新实现/重验）；五项门禁全部 passed；原子发布 result.json。
