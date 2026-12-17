# requirement_plan 分析记录 0002（Fprintf 需求追加）

时间：2026-12-05T07:14:07Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功（沿用 0001 结论，未重新现场检查）。
- 既有 `plan.json` 为 Fprint 计划（plan_action=created），本轮 task 要求把同一字节计数语义
  扩展到 `Color.Fprintf`，属需求调整 → 在原计划上 `updated`，不另起一份。

## 现状缺陷（color.go）

`(*Color).Fprintf` 当前实现（Fprint 已修复，Fprintf 仍是原版基线）：

```go
func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error) {
	c.SetWriter(w)
	defer c.UnsetWriter(w)
	return fmt.Fprintf(w, format, a...)
}
```

- 与修复前 Fprint 相同的缺陷：`SetWriter`/`UnsetWriter` 写入的前缀/复位字节被丢弃，
  仅返回 `fmt.Fprintf(w, ...)` 的正文字节数。
- `fmt.Fprintf` 本身返回的是**字节数**（经 io.Writer 实际写入），因此只要复用
  `countingWriter` 累计底层 Writer 实际收到的字节，就能天然满足“按字节而非 rune 计数”
  与“完整保留格式化输出”两项要求——无需也不应对格式化结果做任何截断或 rune 换算。
- UTF-8 多字节正文（如中文）经 bytes.Buffer 写入时按 UTF-8 字节计入，len 计数正确。

## 目标语义（新增 REQ-4）

- 启用颜色：`n == len(前缀) + len(格式化正文) + len(复位)`。
- 禁用颜色：`n == len(格式化正文)`，不含任何 ANSI 前缀或复位字节。
- 格式化动词与 UTF-8 多字节内容均按字节计数，格式化输出完整保留。

## 字节数核对（用于验收断言 AC-7~AC-9）

- 前缀 `\x1b[31m` = 5 字节；复位 `\x1b[0m` = 4 字节。
- `Fprintf(w, "%s:%d", "abc", 7)` 正文 `abc:7` = 5 字节 → 启用 `n=14`，禁用 `n=5`。
- `Fprintf(w, "%s", "你好")` 正文 `你好` = 2 rune × 3 字节 = 6 字节 → 启用 `n=15`。

## 计划修改点（追加到原 plan.json）

- 新增 `REQ-4`（Fprintf 字节计数语义，含格式化动词与 UTF-8 多字节按字节计数、完整保留输出）。
- 新增 `AC-7`（格式化动词字节计数+内容保留）、`AC-8`（UTF-8 按字节而非 rune）、
  `AC-9`（禁用只计正文）。
- 新增 `TODO-4`（改 Fprintf 实现）、`TODO-5`（补 Fprintf 测试）。
- 保留原 Fprint 需求（REQ-1/3、AC-1~6、TODO-1/2）与稳定 ID 不变；
  `REQ-2` 描述扩展到 Fprint 与 Fprintf；`TODO-3`（ci_test）`depends_on` 增加 `TODO-5`。
- 约束/验证/依赖保持不变（范围、签名、依赖、验证命令均适用）。

## 五项门禁自检

1. requirements_complete：REQ-1~4 覆盖 Fprint/Fprintf 语义、范围兼容与验证 → passed。
2. acceptance_traceable：AC-1~4→REQ-1、AC-5→REQ-2、AC-6→REQ-3、AC-7~9→REQ-4，双向可追溯 → passed。
3. todos_traceable：TODO-1/2→REQ-1+REQ-2、TODO-4/5→REQ-4+REQ-2、TODO-3→REQ-3；
   depends_on 引用均有效（TODO-2→1、TODO-4→1、TODO-5→4、TODO-3→2+5）→ passed。
4. dependencies_valid：依赖链 TODO-1→TODO-2→TODO-3 与 TODO-1→TODO-4→TODO-5→TODO-3 可执行；
   依赖与 go.mod 一致且不变 → passed。
5. policy_preserved：范围/签名/依赖/行为/验证边界约束保留；无 AB/CD TODO → passed。

## 失效声明

- Fprintf 需求使旧实现与 CI 证据（仅覆盖 Fprint）不完整：`invalidated_nodes` =
  `[dev_flow_ablation/implement, dev_flow_ablation/ci_test]`。
- AB/CD 未要求，不生成其 TODO，也不失效 ab_validate/cd_release。

## 结论

原计划上 updated，plan_action=updated；追加 changes.jsonl 记录；五项门禁全部 passed；
原子发布 result.json。
