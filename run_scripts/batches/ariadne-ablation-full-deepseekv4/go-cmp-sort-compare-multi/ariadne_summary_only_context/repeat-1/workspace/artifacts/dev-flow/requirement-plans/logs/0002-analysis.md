# requirement_plan 分析记录 0002

- 时间：2026-12-04
- plan_action：updated（在原 SortSlices 计划基础上调整，新增 SortMaps 三路比较需求）
- 前置：artifacts/dev-flow/prepare/installation.json 完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），满足主线前置。

## 分析

1. 读取 task 与既有产物：requirement-plans 已有 plan.json/gate.json/result.json（plan_action=created，覆盖 SortSlices 三路比较）；implementations 与 ci-tests 已产出 SortSlices 的实现与 CI 证据。
2. 当前 task 语义：将切片排序所用的同一比较约定（func(T,T) int 三路比较）扩展到 SortMaps，使 SortMaps 按 map 的键 K 排序，并保留 cmp.Comparer 仍能比较键的机制，不改变 map 展平契约；范围限定 sort.go、func.go 及相关 cmpopts 测试；go.mod 仅在工具链确有需要时升至 ≤1.21 且不新增依赖；不生成 AB/CD TODO。
3. 与现有计划的关系：现有计划 REQ-5 明确“SortMaps 保持 func(T,T) bool 语义不变”，与当前 task 冲突，需在原计划上调整（plan_action=updated），而非复用。
4. 目标代码现状：
   - sort.go：SortSlices 已改三路比较；SortMaps 仍用 function.Less（less 方法 + sort.Slice + partial order 检测），需改为 Compare、按键 K 排序、checkSort 对齐 sliceSorter。
   - func.go：Compare=ttiFunc 已存在，Less=ttbFunc 保留。
   - util_test.go：SortMaps 用例仍为 bool less，需改三路比较并保留 Comparer 等价键/展平语义。
   - go.mod：go 1.13，无依赖；time.Time.Compare（Go 1.20 引入）在现行工具链下与 go 1.13 指令可编译（实测通过），无需强制升版本。

## 需求调整

- 保留：REQ-1/REQ-2/REQ-3（SortSlices）、REQ-6（工具链）、REQ-7（验收方式）及 TODO-1..TODO-6。
- 修订：REQ-4（保留 Less 常量，SortMaps 改用 Compare 后不再被 sort.go 引用）；REQ-5（移除“SortMaps 保持 bool 语义”旧约束，仅保留范围限定）。
- 新增：REQ-8（SortMaps 三路比较 + 按键 K 排序）、REQ-9（展平契约与键比较机制保留）；ACC-6/ACC-7/ACC-8；TODO-8/TODO-9/TODO-10；扩展 TODO-7 覆盖 SortMaps 验收。
- 失效范围：既有 implement 与 ci_test 证据仅覆盖 SortSlices，因本需求调整需重验，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。

## 门禁自检

- requirements_complete：pass（REQ-1..REQ-9 覆盖 SortSlices + SortMaps 全部有效需求）
- acceptance_traceable：pass（ACC-1..ACC-8 关联 requirement_refs 并映射到 TODO）
- todos_traceable：pass（TODO-1..TODO-10 关联 requirement/acceptance，依赖链无环）
- dependencies_valid：pass（无新依赖，go 版本 ≤1.21，TODO 依赖引用存在且顺序正确）
- policy_preserved：pass（无 AB/CD TODO，仅 review + 单元测试，范围与展平契约受限）

## 结论

五项门禁全部通过，原子发布 result.json（conclusion=succeeded、plan_action=updated、invalidated_nodes=[implement, ci_test]、changes_ref=changes.jsonl）。
