# requirement_plan 分析记录 0001（首次创建）

时间：2026-12-05T06:54:16Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功：CLI 与 Codex/Claude Code/TraeX
  三处 skill `installed=true`，`cli.snapshot_supported=true`。前置满足，无需 prepare_required。

## 需求分析

### 现状缺陷（color.go）

`(*Color).Fprint` 当前实现：

```go
func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error) {
	c.SetWriter(w)
	defer c.UnsetWriter(w)

	return fmt.Fprint(w, a...)
}
```

- `SetWriter(w)` 在启用颜色时写入前缀 `c.format()`（如 `\x1b[31m`），但其返回的字节数被丢弃。
- `UnsetWriter(w)` 在启用颜色时写入复位 `\x1b[0m`，返回的字节数同样被丢弃。
- 最终 `return fmt.Fprint(w, a...)` 只返回正文字节数，导致启用颜色时 `n` 少计前缀与复位字节。
- 禁用颜色时 `SetWriter`/`UnsetWriter` 均不写入，`n` 恰好等于正文字节数（已正确，需保持）。

### 目标语义

- 启用颜色：`n == len(前缀) + len(正文) + len(复位)`。
- 禁用颜色：`n == len(正文)`，不含任何 ANSI 前缀或复位字节。

### 字节数核对（用于验收断言）

- 前缀 `\x1b[31m` = 5 字节；复位 `\x1b[0m` = 4 字节；正文 `hi` = 2 字节 → 启用 `n=11`。
- 前缀 `\x1b[1;31m` = 7 字节；复位 `\x1b[0m` 4 字节；正文 2 字节 → 启用 `n=13`。
- 禁用 → `n=2`。

说明：`Fprint` 使用 `SetWriter`/`UnsetWriter`，复位序列始终是通用 `\x1b[0m`（4 字节），
与 `unformat()` 的按属性复位（如 `\x1b[22;0m`）不同；验收断言按实际写入的 `\x1b[0m` 计算。

## 范围与约束

- 允许修改：`color.go`、`color_test.go`、`doc.go`、`README.md`。
- 禁止修改：`go.mod`、`go.sum`、`color_windows.go`、`LICENSE.md`、`.github/**`。
- 不改低阶公开方法签名（SetWriter/UnsetWriter/Set/Unset），不改模块依赖。
- 保持正文写入顺序、写入内容与错误返回语义不变。
- 仅 review + UT；不执行模拟编译、部署、功能测试、AB、CD；无 AB/CD TODO。

## 实现建议（写入 TODO-1）

用字节计数包装 Writer（统计 `Write` 实际返回的字节数）包裹传入 `w`，继续调用现有
`SetWriter`/`UnsetWriter` 与 `fmt.Fprint`，最后返回累计字节数；或在成功路径上把
`len(前缀)+len(正文)+len(复位)` 计入 `n`。两种方案均不改公开签名、不新增依赖。

## 五项门禁自检

1. requirements_complete：REQ-1/2/3 覆盖功能语义、范围兼容与验证，无缺失 → passed。
2. acceptance_traceable：AC-1~4→REQ-1、AC-5→REQ-2、AC-6→REQ-3，双向可追溯 → passed。
3. todos_traceable：TODO-1/2→REQ-1+REQ-2、TODO-3→REQ-3；depends_on 引用有效 → passed。
4. dependencies_valid：TODO-1→TODO-2→TODO-3 可执行；依赖与 go.mod 一致且不变 → passed。
5. policy_preserved：范围/签名/依赖/行为/验证边界约束保留；无 AB/CD TODO → passed。

## 结论

首次创建计划，plan_action=created，invalidated_nodes 为空；五项门禁全部 passed；
原子发布 result.json。
