# requirement_plan 分析与自检记录

时间：2026-11-27T17:42:28Z
plan_action：updated（已有计划需修改：补充文档目标并固化仅文档说明范围）

## 1. 输入与既有产物

- 本次 task：在 `cmp/cmpopts/sort.go` 公开 GoDoc 中补充并修正 `SortSlices` 与 `SortMaps` 用户可见说明，正确描述两种允许签名（`func(T,T) bool` 布尔 less 与 `func(T,T) int` 三路比较）、三路比较方向（负=小于、零=相等、正=大于；「小于」返回任意负值、不保证恰好 -1）、切片比较为零时保持相等元素相对顺序（稳定排序）、map 键须形成全序。固化范围约束为仅文档说明、不新增功能或行为变更；验收标准为本地 review 通过、执行 `go test -count=1 ./...` 保存命令/退出码/结果后结束本轮，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。
- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（四轮累积：功能实现 + SortMaps 扩展 + 输入校验保护 + 回归验收），本次在原计划上修改，不另建计划。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 已存在且 installed=true、snapshot_supported=true，不重新现场检查。

## 2. 需求分析

- 现有功能需求 REQ-1..REQ-12 已覆盖三路比较实现、稳定性、非破坏、bool less 兼容、范围/依赖、验收方式、SortMaps 三路比较、展平契约、cmp.Comparer 机制、错误签名与类型化 nil 拒绝，均保留。
- 本轮为文档目标，缺口：GoDoc 需正确描述两种允许签名与三路比较方向（含「小于」返回任意负值、不保证恰好 -1）——新增 REQ-13；切片稳定与 map 键全序说明——新增 REQ-14；仅文档说明、不新增功能或行为变更的范围——新增 REQ-15。
- 验收方式扩展：既有 REQ-6 已覆盖「仅本地 review 与 go test -count=1 ./... 保存命令/退出码/结果、不执行模拟编译/部署/功能测试/AB/CD」，本轮补充「任何代码或文档变更完成后…后结束本轮」「全程无需人工确认」，故更新 REQ-6 title/statement。
- 读取 `cmp/cmpopts/sort.go`：SortSlices 与 SortMaps 的公开 GoDoc 已提及 `func(T,T) int` 三路比较（负/零/正），但未说明「小于」返回任意负值、不保证恰好 -1，也未显式说明切片稳定排序（SortSlices）与 map 键全序对三路比较的约束（SortMaps），故本轮为注释补充修正，不改代码逻辑。
- 无 AB/CD 需求，不生成 AB/CD TODO。

## 3. 计划修改

- 新增 REQ-13（两种签名与三路方向，含任意负值不保证 -1）、REQ-14（切片稳定与 map 键全序）、REQ-15（仅文档说明、不新增功能或行为变更）。
- 更新 REQ-6：改为「任何代码或文档变更完成后仅本地 review 与 go test -count=1 ./... 保存命令/退出码/结果后结束本轮…全程无需人工确认」，并保留测试完整性要求。
- 新增 AC-16（REQ-13）、AC-17（REQ-14）、AC-18（REQ-15）、AC-19（REQ-6）。
- 新增 TODO-12（implement，更新 sort.go 公开 GoDoc，仅注释）、TODO-13（ci_test，review+go test 保存命令/退出码/结果，无需人工确认）、TODO-14（ci_test，核验范围仅 sort.go 注释、无行为变更）。
- constraints：allowed_paths 收紧为 `cmp/cmpopts/sort.go`；forbidden_paths 改为「仅可改 SortSlices/SortMaps 公开 GoDoc 注释，代码逻辑不得改动」等；behavior_policy 增加「本轮仅文档说明、不新增功能、不改变运行行为」；verification_scope 增加「后结束本轮、全程无需人工确认」。
- 保留未受影响内容与稳定 ID：REQ-1..REQ-12（除 REQ-6 更新）、AC-1..AC-15、TODO-1..TODO-11、plan_id 均不变；仅更新 summary、updated_at、source-files.json 的 sort.go 条目。

## 4. 五项门禁自检

- requirements_complete=passed：REQ-1..REQ-15 覆盖全部要求，文档目标由 REQ-13/14/15 承接，验收方式由 REQ-6 承接，无 AB/CD 需求。
- acceptance_traceable=passed：AC-1..AC-19 均映射到需求，REQ-1..REQ-15 均被覆盖。
- todos_traceable=passed：TODO-1..TODO-14 均带需求/验收映射，每条 AC 均被覆盖，无 AB/CD TODO。
- dependencies_valid=passed：TODO-12 无依赖，TODO-13/14 依赖 TODO-12，无环，顺序可执行。
- policy_preserved=passed：保留 bool less 行为/语义、错误签名与类型化 nil 拒绝、展平契约、cmp.Comparer 机制、go.mod 约束；本轮按用户指令收紧为仅文档说明、未放宽任何约束；未新增 AB/CD 需求。

## 5. 产物

- input.json / plan.json / plan.md / source-files.json / gate.json / changes.jsonl / result.json 已写入 `artifacts/dev-flow/requirement-plans/`。
- result.json：plan_action=updated，invalidated_nodes=[dev_flow/implement, dev_flow/ci_test]；changes.jsonl 追加本轮需求调整记录。
- 本地 review 与 `go test -count=1 ./...` 属后续 ci_test 阶段，本 Node 不执行。
