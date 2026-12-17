# requirement_plan 分析与自检记录

时间：2026-11-27T15:22:35Z
plan_action：updated（已有计划需修改：SortMaps 由不扩展改为接受三路比较）

## 1. 输入与既有产物

- 本次 task：将三路比较 `func(T,T) int` 约定从 SortSlices 扩展到 SortMaps，按键对 map 的键排序；保留后续 `cmp.Comparer` 仍能比较键的机制、不改变 map 展平契约、兼容现有布尔 less 调用方；范围与 go.mod 约束不变；不生成 AB/CD TODO。
- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（SortSlices 轮创建），本次在原计划上修改，不另建计划。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 已存在且 installed=true、snapshot_supported=true，不重新现场检查。

## 2. 需求分析

- 读取 `cmp/cmpopts/sort.go`：SortSlices 已接受 `function.Less` 与 `function.Compare`；SortMaps 现仅接受 `function.Less`，`mapSorter` 展平为 `[]struct{K,V}` 后 `sort.Slice` 排序并用 `checkSort` 校验全序。本轮将 SortMaps 扩展为同样接受 `function.Compare`，保持展平结构不变。
- 读取 `cmp/internal/function/func.go`：`ttiFunc`/`Compare` 已在 SortSlices 轮实现，SortMaps 直接复用，本轮预期无需改动。
- 读取 `cmp/cmpopts/util_test.go`：`SortSlices(strings.Compare)` 已改为有效；`SortMaps(strings.Compare)` 仍断言 panic，本轮需改为有效并新增 SortMaps 三路比较用例。
- 读取 `go.mod`：go 1.13，无新依赖；SortMaps 三路比较复用现有 `sort.Slice` 等 API，无需提升 Go 版本，go.mod 预期保持不变。

## 3. 计划修改

- 修改 REQ-5（范围与依赖约束）：移除『SortMaps 保持不变』，改为『除 SortSlices 与 SortMaps 三路比较扩展外其它不相关行为不变』。
- 新增 REQ-7（SortMaps 三路比较按键排序）、REQ-8（map 展平契约不变）、REQ-9（cmp.Comparer 比较键机制保留）。
- 修改 AC-5（SortMaps 由不扩展改为接受两种签名且 bool less 不回归）；新增 AC-8（签名校验）、AC-9（排序与部分序）、AC-10（展平契约）、AC-11（cmp.Comparer 机制）。
- 修改 TODO-2/TODO-4 详情（去除与 SortMaps 不扩展相关的过时表述，SortMaps 相关调整交由新增 TODO）；更新 TODO-5/TODO-6 依赖以包含新增 TODO-7/TODO-8；新增 TODO-7（SortMaps 代码）、TODO-8（SortMaps 测试）。
- 保留未受影响内容与稳定 ID：REQ-1..REQ-4、REQ-6、AC-1..AC-4、AC-6..AC-7、TODO-1、TODO-3、plan_id 均不变。

## 4. 五项门禁自检

- requirements_complete=passed：REQ-1..REQ-9 覆盖 SortSlices 与 SortMaps 全部要求，无 AB/CD 需求。
- acceptance_traceable=passed：AC-1..AC-11 均映射到需求，REQ-1..REQ-9 均被覆盖。
- todos_traceable=passed：TODO-1..TODO-8 均带需求/验收映射，每条 AC 均被覆盖，无 AB/CD TODO。
- dependencies_valid=passed：依赖无环，ci_test TODO 依赖全部实现 TODO，顺序可执行。
- policy_preserved=passed：保留 bool less 行为、展平契约、cmp.Comparer 机制、go.mod 约束；范围与验收范围未放宽。

## 5. 产物

- input.json / plan.json / plan.md / source-files.json / gate.json / changes.jsonl / result.json 已写入 `artifacts/dev-flow/requirement-plans/`。
- result.json：plan_action=updated，invalidated_nodes=[dev_flow/implement, dev_flow/ci_test]；changes.jsonl 记录需求调整与受影响项。
- 本地 review 与 `go test -count=1 ./...` 属后续 ci_test 阶段，本 Node 不执行。
