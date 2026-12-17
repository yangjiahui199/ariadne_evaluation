# requirement_plan 分析记录 0003（首个写入错误传播需求追加）

时间：2026-12-05T07:46:18Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功（沿用 0001 结论，未重新现场检查）。
- 既有 `plan.json` 已含 Fprint（REQ-1）与 Fprintf（REQ-4）字节计数需求；本轮 task 要求
  新增“传播第一个写入错误并停止后续片段”语义，属需求调整 → 在原计划上 `updated`，不另起一份。

## 现状缺陷（color.go，本轮仅分析、不实现）

`(*Color).Fprint` / `(*Color).Fprintf` 当前实现（字节计数已用 countingWriter 修复）：

```go
func (c *Color) Fprint(w io.Writer, a ...interface{}) (n int, err error) {
	cw := &countingWriter{Writer: w}
	c.SetWriter(cw)
	defer func() { c.UnsetWriter(cw); n = cw.n }()
	return fmt.Fprint(cw, a...)
}
```

- `SetWriter` / `UnsetWriter` 不返回错误（`*Color` / 无返回值），签名受保护不可改；
  其内部的 `fmt.Fprint(w, c.format())` 与 `fmt.Fprintf(w, "%s[%dm", escape, Reset)` 的错误被吞掉。
- 前缀写入错误时：`SetWriter` 忽略错误，正文与复位仍会继续写，返回 err 为正文的（通常 nil），
  错误未被传播。
- 正文写入错误时：`defer` 仍无条件调用 `UnsetWriter` 写入复位，违反“错误后不写后续片段”。
- 复位写入错误时：`defer` 中 `UnsetWriter` 的错误被吞掉，方法返回 err 为正文的 nil。
- 唯一有利条件：`countingWriter.Write` 已无条件 `cw.n += n`，因此部分字节（出错那次局部 n）
  已被累计；只需再记录首个错误并按错误状态停止后续片段。

## 目标语义（新增 REQ-5）

启用颜色时三个片段：前缀 `c.format()`（如 `\x1b[31m`）、正文/格式化正文、复位 `\x1b[0m`：

- 第一个写入错误被原样传播为返回 err，不被后续片段覆盖或吞掉。
- 返回 n 等于截至错误点底层 Writer 实际收到的总字节数，含出错那次局部 Write 的 n。
- 错误发生后不再写后续片段：前缀失败→不写正文/复位；正文失败→不写复位；复位失败→无后续片段。
- 禁用颜色（NO_COLOR / 全局 NoColor / DisableColor）只写正文一个片段，按同规则传播正文错误。
- 低阶公开方法 `SetWriter`/`UnsetWriter`/`Set`/`Unset` 签名与既有行为（仍不返回错误）不变，
  Fprint/Fprintf 通过内部字节+错误跟踪 Writer 捕获片段结果，保持低阶接口兼容。

## 错误场景字节数核对（用于验收断言 AC-10~AC-15，启用颜色、New(FgRed)、正文 "hi"）

- 前缀 `\x1b[31m` = 5 字节；正文 `hi` = 2 字节；复位 `\x1b[0m` = 4 字节。
- 前缀错误（累计 2 字节后失败）：n==2，实收 `\x1b[`（2 字节），不写正文/复位。
- 正文错误（累计 6 字节后失败，前缀 5 + 正文首字节 `h`）：n==6，实收 `\x1b[31mh`，不写复位。
- 复位错误（累计 9 字节后失败，前缀 5 + 正文 2 + 复位前 2 字节 `\x1b[`）：n==9，
  实收 `\x1b[31mhi\x1b[`。
- Fprintf 用 `Fprintf(fw, "%s", "hi")` 得到相同字节布局，AC-13~AC-15 与 AC-10~AC-12 一一对应。

## 计划修改点（追加到原 plan.json）

- 新增 `REQ-5`（Fprint/Fprintf 传播第一个写入错误、返回含部分 n 的累计字节、错误后停止
  后续片段、保留低阶接口兼容）。
- 新增 `AC-10~AC-12`（Fprint 前缀/正文/复位错误）、`AC-13~AC-15`（Fprintf 前缀/正文/复位错误）。
- 新增 `TODO-6`（改 Fprint 实现）、`TODO-7`（补 Fprint 错误测试）、`TODO-8`（改 Fprintf 实现）、
  `TODO-9`（补 Fprintf 错误测试）。
- 收敛既有措辞：`REQ-2` 描述与 `AC-5` criteria 中“错误返回语义保持现状”改为仅约束低阶公开方法，
  Fprint/Fprintf 的错误语义改由 `REQ-5` 定义；`AC-5` 的 requirement_ids 增加 `REQ-5`。
- `TODO-3`（ci_test）`depends_on` 增加 `TODO-7`、`TODO-9`。
- 约束/验证/依赖保持不变（范围、签名、依赖、验证命令均适用）。

## 五项门禁自检

1. requirements_complete：REQ-1~5 覆盖字节计数语义、错误传播语义、范围兼容与验证 → passed。
2. acceptance_traceable：AC-1~4→REQ-1、AC-5→REQ-2+REQ-5、AC-6→REQ-3、AC-7~9→REQ-4、
   AC-10~12→REQ-5、AC-13~15→REQ-5，双向可追溯 → passed。
3. todos_traceable：TODO-6/7→REQ-5+REQ-2、TODO-8/9→REQ-5+REQ-2、TODO-3→REQ-3；
   depends_on 引用均有效（TODO-6→1、TODO-7→6、TODO-8→4+6、TODO-9→8、TODO-3→2+5+7+9）→ passed。
4. dependencies_valid：依赖链 TODO-1→TODO-6→{TODO-7, TODO-8}、TODO-4→TODO-8→TODO-9、
   TODO-3 收敛全部实现与测试 TODO，可执行、无环；依赖与 go.mod 一致且不变 → passed。
5. policy_preserved：范围/签名/依赖/行为/验证边界约束保留；低阶公开方法签名不变；无 AB/CD TODO
   → passed。

## 失效声明

- 错误传播需求使旧实现与 CI 证据（仅覆盖字节计数）不完整：`invalidated_nodes` =
  `[dev_flow_ablation/implement, dev_flow_ablation/ci_test]`。
- AB/CD 未要求，不生成其 TODO，也不失效 ab_validate/cd_release。

## 结论

原计划上 updated，plan_action=updated；追加 changes.jsonl 记录；五项门禁全部 passed；
原子发布 result.json。
