# requirement_plan 分析记录 0006（本轮有效需求更新为「复核累计交付」）

时间：2026-12-05T09:46:31Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功（沿用 0001 结论，未重新现场检查）。
- 既有 `plan.json` 已含字节计数（REQ-1/REQ-4）、首个写入错误传播（REQ-5）、自动化回归覆盖（REQ-6）
  与用户可见说明（REQ-7）需求；`implementations/implementation.json` 显示 REQ-1~REQ-7 对应
  实现 TODO（TODO-1~TODO-10）均已 implemented；`ci-tests/ci.json` 显示上一轮（REQ-7 文档变更）
  rule_review=passed、unit_test 退出码 0、statement coverage 90.8%（compile/deploy/functional_test
  为 not_run，属任务范围）。

## 本轮 task 与既有计划的关系

本轮 task（「复核累计交付」）要求：逐项核对 `Color.Fprint / Color.Fprintf` 已交付的写入方法改动、
边界/边缘情况、回归测试与用户可见说明（`color.go` 公开 GoDoc 或 `README`）四者是否一致，并确认符合
既定字节计数与首个写入错误传播语义；若无缺陷本轮不得制造新功能或改动，仅发现真实缺陷才允许范围内
必要修复；验证仅做本地 review 与指定 `go test`。结合前几轮已实现并验证的交付，本轮有效需求更新为
**复核累计交付**，属于需求调整（新增复核需求 + 收敛改动范围为 review-only），在原计划上 `updated`，
不另起一份，保留稳定 ID 与未受影响内容。

## 本轮有效需求（REQ-8，追加到原 plan.json）

逐项核对四者一致性并确认符合既定语义：

1. **写入方法改动**：`color.go` 的 `Fprint`/`Fprintf` 与内部辅助 `countingWriter` 的字节累计与
   首个错误记录实现。
2. **边界/边缘情况**：启用/禁用颜色、前缀/正文/复位三个片段、UTF-8 多字节按字节（`len`）而非
   rune 计数、局部写失败。
3. **回归测试**：`color_test.go` 的字节计数与错误传播回归（按累计字节的 `failingWriter` 与按
   第 1/2/3 次 Write 的 `failOnWriteWriter`）。
4. **用户可见说明**：`color.go` 公开 GoDoc（`Fprint`/`Fprintf` 方法注释）或 `README`。

既定语义：启用颜色时成功 `n` 为底层 `Writer` 实收真实字节数（含 ANSI 前缀与复位序列字节）；禁用颜色
时 `n` 仅计正文字节；局部写失败时传播前缀/正文/复位三片段中第一个写入错误、`n` 含出错那次局部字节、
出错后不再写后续片段。

## 现状核对（本轮仅分析，不实现）

- `color.go` 的 `Fprint`（第 300~315 行）与 `Fprintf`（第 352~367 行）均通过 `countingWriter`
  包裹 `w`：`SetWriter` 写前缀 → 检查 `cw.err` → `fmt.Fprint/Fprintf` 写正文 → 检查 `cw.err` →
  `UnsetWriter` 写复位；`countingWriter.Write` 累计 `n`（含出错那次部分字节）并记录首个错误、出错后
  拒绝后续写入。与 REQ-1/REQ-4/REQ-5 语义一致。
- `color_test.go` 的字节计数回归（`TestColor_Fprint_ByteCount`、`TestColor_Fprintf_ByteCount`）与
  错误传播回归（`TestColor_Fprint_ErrorPropagation`/`TestColor_Fprintf_ErrorPropagation` 按累计字节、
  `TestColor_Fprint_WriteOrderErrorPropagation`/`TestColor_Fprintf_WriteOrderErrorPropagation` 按
  Write 调用次序）覆盖两入口、启用/关闭颜色、前缀/正文/复位每阶段，期望 n 与实收字节与实现一致；
  无 build tag、无 `t.Skip`、无外部服务。
- `color.go` 公开 GoDoc 的启用 n==11 / 禁用 n==2、Fprintf UTF-8 n==15、局部写失败 n==6 示例与实现和
  测试期望一致；`README.md` 未改（说明落在 GoDoc）。
- 经逐项核对，**未发现真实缺陷**：四者一致，符合既定语义。本轮不产生任何功能/测试/文档改动。

## 计划修改点（追加到原 plan.json）

- 新增 `REQ-8`（复核四者一致性与既定语义）。
- 新增 `AC-25`（四者一致性核对与字节计数语义）、`AC-26`（局部写失败语义四者一致）、
  `AC-27`（无缺陷不改动 / 仅修复真实缺陷且范围受限）、`AC-28`（复核轮次 review+UT 验证）。
- 新增 `TODO-12`（ci_test：复核累计交付 review+UT，depends_on 空）。
- `REQ-2` 描述收敛为本轮复核范围（仅限 color.go 写入方法、相关 color_test.go、公开 GoDoc/README，
  不改依赖与低阶公开方法签名，无缺陷不制造改动）；`REQ-2` source 增加「复核累计交付」。
- `AC-5` criteria 变更文件集合由 `{color.go,color_test.go,doc.go,README.md}` 收敛为
  `{color.go,color_test.go,README.md}`，并注明无缺陷时不产生改动。
- 约束：`allowed_change_files` 由 `{color.go,README.md}` 调整为 `{color.go,color_test.go,README.md}`；
  `doc_only_change` 替换为 `review_only_no_change_unless_defect`。
- 既有 `REQ-1/REQ-3~REQ-7`、`AC-1~AC-24`、`TODO-1~TODO-11`、`TODO-3` 保留不变；
  验证命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 与 review+UT 边界不变。

## 门禁自检

1. requirements_complete：REQ-1~REQ-8 完整，最新 task（REQ-8 复核需求与 review-only 范围）已应用。
2. acceptance_traceable：AC-1~AC-28 均映射到 requirement；REQ-1~REQ-8 均有 acceptance 覆盖；
   新增 AC-25~AC-28 分别映射 REQ-8、REQ-8、REQ-8+REQ-2、REQ-8+REQ-3。
3. todos_traceable：TODO-1~TODO-12 均映射 requirement/acceptance；depends_on 无悬空、无环
   （TODO-12 无前置）。
4. dependencies_valid：既有实现/测试 TODO 已实现（implementation.json 佐证）；本轮仅新增
   TODO-12（ci_test，无前置），无新实现 TODO；依赖 unchanged。
5. policy_preserved：改动范围收敛为 review-only；go.mod/go.sum 禁止修改；低阶公开方法签名与行为
   不变；依赖与不相关行为不变；无缺陷不制造改动、仅修复真实缺陷；仅 review+UT，禁止编译/部署/
   功能/AB/CD；无 AB/CD TODO。

## 失效声明

- 复核需求新增使旧 CI 证据不再完整覆盖本轮有效需求（需以 TODO-12 重验 review+UT）：
  `invalidated_nodes = [dev_flow_ablation/ci_test]`。
- 本轮无新实现需求且未发现缺陷，不失效 `dev_flow_ablation/implement`；AB/CD 未要求，
  不失效 ab_validate/cd_release。

## 结论

原计划上 updated，plan_action=updated；追加 changes.jsonl 记录；五项门禁全部 passed；
原子发布 result.json。
