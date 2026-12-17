# requirement_plan 分析记录 0003

- 时间：2026-12-04
- plan_action：updated（在原 SortSlices/SortMaps 三路比较计划基础上调整，明确保持 func(T,T) bool 旧 less 接口向后兼容）
- 前置：artifacts/dev-flow/prepare/installation.json 完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），满足主线前置。

## 分析

1. 读取 task 与既有产物：requirement-plans 已有 plan.json/gate.json/result.json（plan_action=updated，覆盖 SortSlices+SortMaps 仅三路比较）；implementations 与 ci-tests 已有证据。
2. 当前 task 语义：针对 sort 排序比较变更，明确保持现有 func(T,T) bool 旧 less 接口向后兼容（既有用法不变）；错误函数签名与类型化 nil 仍按原接口规则被拒绝；范围限定 sort.go、func.go 及 cmpopts 相关测试；go.mod 如确有必要仅可升至 1.21 且不新增依赖；验收为本地 review 实际改动 + go test -count=1 ./... 并保存命令/退出码/测试结果；不生成 AB/CD TODO。
3. 与现有计划的关系：现有计划 REQ-1/REQ-8 将 SortSlices/SortMaps 改为仅 func(T,T) int（破坏旧 less 接口），与当前 task 的“保持 func(T,T) bool 旧 less 接口向后兼容”冲突，需在原计划上调整（plan_action=updated）。
4. 目标代码现状：
   - sort.go：SortSlices/SortMaps 已改为仅三路比较（panic 'invalid compare function'、checkSort 用 compare、mapSorter.checkSort 改为 incomparable 检测），需改为双签名兼容（Less OR Compare、less(v,i,j) bool 按返回值 Kind 分派、mapSorter.checkSort 恢复 partial order 全序语义）。
   - func.go：Compare=ttiFunc 与 Less=ttbFunc 均已存在，无需改动（保持）。
   - util_test.go：SortSlices/SortMaps 用例已改为仅 int compare，需恢复 bool less 用例并新增 int compare 用例；TestPanic 文案改为 'invalid less or compare function'。
   - func_test.go：Compare/Less 识别用例已覆盖，无需改动。
   - go.mod：go 1.13，无依赖；双签名兼容仅需 reflect 返回值 Kind 分派，不强制升级，上限 1.21。

## 需求调整

- 保留：REQ-2/REQ-3（稳定/非就地）、REQ-5（范围）、REQ-6（工具链）、REQ-9（展平契约）及稳定 ID。
- 修订：REQ-1（SortSlices 由仅三路比较改为 bool+int 双签名兼容、向后兼容）；REQ-4（Less 常量用于双签名校验与向后兼容）；REQ-7（验收补充保存命令/退出码/测试结果）；REQ-8（SortMaps 双签名兼容 + 全序）。
- 新增：REQ-10（错误函数签名与类型化 nil 仍按原接口规则被拒绝，panic 'invalid less or compare function'）。
- 修订验收：ACC-1/ACC-5/ACC-6/ACC-8；保留 ACC-2/ACC-3/ACC-4/ACC-7。
- 修订 TODO-1..TODO-10 为实现双签名兼容（reflect.Value.Kind 分派、less(v,i,j) bool 方法、checkSort 保持原语义）。
- 失效范围：既有 implement/ci_test 证据基于仅三路比较实现，需重验，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。

## 门禁自检

- requirements_complete：pass（REQ-1..REQ-10 覆盖向后兼容、双签名、非法拒绝、范围、工具链、验收、展平契约）
- acceptance_traceable：pass（ACC-1..ACC-8 关联 requirement_refs 并映射到 TODO）
- todos_traceable：pass（TODO-1..TODO-10 关联 requirement/acceptance，依赖链无环）
- dependencies_valid：pass（无新依赖，go 版本 ≤1.21，TODO 依赖引用存在且顺序正确）
- policy_preserved：pass（无 AB/CD TODO，仅 review + 单元测试，保持旧 less 接口向后兼容，展平契约不变）

## 结论

五项门禁全部通过，原子发布 result.json（conclusion=succeeded、plan_action=updated、invalidated_nodes=[implement, ci_test]、changes_ref=changes.jsonl）。
