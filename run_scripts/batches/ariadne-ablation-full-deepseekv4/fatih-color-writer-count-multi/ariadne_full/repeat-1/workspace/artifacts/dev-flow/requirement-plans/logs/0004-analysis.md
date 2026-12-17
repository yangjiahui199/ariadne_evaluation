# requirement_plan 分析记录 0004（自动化回归覆盖要求追加）

时间：2026-12-05T08:24:30Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功（沿用 0001 结论，未重新现场检查）。
- 既有 `plan.json` 已含 Fprint（REQ-1）、Fprintf（REQ-4）字节计数与首个写入错误传播（REQ-5）需求；
  本轮 task 要求为 Fprint/Fprintf 补充「可被指定 go test 实际发现并运行」的自动化回归，属需求调整 →
  在原计划上 `updated`，不另起一份，保留稳定 ID 与未受影响内容。

## 本轮 task 与既有计划的关系

本轮 task 在既有字节计数 + 错误传播计划之上，新增回归覆盖要求，并明确了两处细化：

1. **可发现/可运行**：新增回归必须能被
   `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行。
2. **故障 Writer 机制细化**：故障 Writer 改为按 **Write 调用次序**（第 1/2/3 次 Write 分别对应
   前缀/正文/复位）返回部分字节与 sentinel 错误，取代既有 AC-10~AC-15 中「按累计字节判定失败点」的表述。
3. **保留约束**：不跳过旧用例（无 t.Skip）、不放松或删除既有断言、不使用真实外部服务。

其中第 2 点为既有 AC-10~AC-15 验收机制的调整（不影响实现 TODO 依赖，只改测试侧故障 Writer）；
第 1、3 点为新增需求 REQ-6。

## 现状核对（仅分析，不实现）

- `color.go` 中 `Fprint`/`Fprintf` 已用 `countingWriter` 累计字节并记录首个错误，`Write` 在出错后
  拒绝后续写入；三段顺序为 SetWriter（前缀）→ 检查错误 → fmt.Fprint/Fprintf（正文）→ 检查错误 →
  UnsetWriter（复位），满足 REQ-5 语义。
- `color_test.go` 现有 `failingWriter` 按**累计字节**判定失败点（`failAfter`），`TestColor_Fprint_ErrorPropagation`
  与 `TestColor_Fprintf_ErrorPropagation` 使用它。本轮 task 要求故障 Writer 按**第 1/2/3 次 Write** 判定，
  故测试辅助 Writer 需由「累计字节」改为「Write 调用次序」（failOn + 局部字节数），断言期望值不变。

## Write 调用次序与字节核对（启用颜色、New(FgRed)、正文 "hi"）

`fmt.Fprint`/`fmt.Fprintf` 每次调用只做一次 `w.Write`，故 Fprint/Fprintf 的 Write 序列确定：

1. 第 1 次 Write = 前缀 `\x1b[31m`（5 字节）；故障时返回局部 2 字节 `\x1b[` + sentinel → n==2。
2. 第 2 次 Write = 正文 `hi`（2 字节）；故障时返回局部 1 字节 `h` + sentinel → n==5+1==6。
3. 第 3 次 Write = 复位 `\x1b[0m`（4 字节）；故障时返回局部 2 字节 `\x1b[` + sentinel → n==5+2+2==9。

Fprintf 用 `Fprintf(fw, "%s", "hi")` 得到相同字节布局；期望 n 与实收字节与既有 AC-10~AC-15 完全一致，
仅故障点触发方式从「累计字节」改为「Write 调用序号 + 局部字节数」。关闭颜色时只写正文一个片段
（第 1 次 Write），故障时返回局部 1 字节 + sentinel → n==1、实收 `h`。

## 计划修改点（追加到原 plan.json）

- 新增 `REQ-6`（自动化回归可被指定 go test 发现并运行，覆盖两入口/两场景/每阶段写入错误，故障
  Writer 按第 1/2/3 次 Write，且不跳过旧用例、不放松或删除既有断言、无真实外部服务）。
- 调整 `AC-10~AC-15`：criteria 与 verify_method 由「累计字节失败写入器」改为「按 Write 调用次序
  失败写入器（第 1/2/3 次 Write 返回局部字节 + 哨兵错误）」，期望 n 与实收字节不变；requirement_ids
  增加 REQ-6。
- 新增 `AC-16`（可发现/可运行）、`AC-17`（故障 Writer 按 Write 次序 + 两入口）、`AC-18`（保留既有
  用例与断言、无外部服务）、`AC-19`（关闭颜色单一正文片段错误，两入口 × 三禁用方式）。
- 更新 `TODO-2`/`TODO-5`/`TODO-7`/`TODO-9`：纳入 REQ-6 与 AC-16/AC-18（及 AC-17/AC-19），描述补充
  可发现/可运行、故障 Writer 按 Write 次序、不跳过旧用例、不放松既有断言、无外部服务；`TODO-3`
  纳入 REQ-6 与 AC-16，补充「确认新增回归被 go test 发现并运行」。
- 约束新增 `no_skip_existing_tests`、`no_relax_or_delete_existing_assertions`、`no_external_services`；
  `verification.test_command` 与验证边界保持不变。

## 门禁自检

- requirements_complete：REQ-1~REQ-6 完整，最新 task（REQ-6 及故障 Writer 机制）已应用。
- acceptance_traceable：AC-1~AC-19 均映射到 requirement；REQ-1~REQ-6 均有 acceptance 覆盖。
- todos_traceable：TODO-1~TODO-9 均映射 requirement/acceptance；depends_on 无悬空、无环。
- dependencies_valid：TODO 依赖链可执行；实现 TODO 先于 ci_test TODO；依赖 unchanged。
- policy_preserved：改动范围、禁止文件、低阶公开方法、依赖、不相关行为、review+UT 边界、无 AB/CD
  TODO 均保留，且新增保留约束（不跳过/不放松/无外部服务）已入计划。
