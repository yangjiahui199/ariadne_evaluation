# 0004 需求分析：回归测试需求（SortSlices / SortMaps）

- 时间：2026-12-04
- 结论：修改原计划（plan_action=updated），门禁五项全部通过。

## 复用 / 修改判定

现有 plan.json 已覆盖 SortSlices/SortMaps 双签名兼容（REQ-1..REQ-10、ACC-1..ACC-8、TODO-1..TODO-10）。本轮 task 在原基础上新增回归测试需求与约束，属于语义调整，选择「修改」：

1. 明确分别验证两者接受 `func(T,T) int` 比较器且排序行为符合预期、旧 `func(T,T) bool` less 用法、非法签名被拒绝或按预期报错。
2. 新增约束：所有测试必须能被 `go test -count=1 ./...` 自动发现并运行；不得跳过旧用例、不得放松既有断言、不得引入真实外部服务。
3. 新增验收：测试代码 diff 覆盖上述场景、`go test -count=1 ./...` 最终退出码为 0、本轮范围仅限本地 review 与单元测试。

既有 REQ-1..REQ-10、ACC-1..ACC-8、TODO-1..TODO-10 语义仍有效，予以保留；仅追加/调整回归测试相关项，稳定 ID 不变。

## 本次调整

- 需求：新增 REQ-11（回归测试范围、可发现性、既有用例保留、无外部服务）。
- 验收：新增 ACC-9（三类回归场景 + 退出码 0 + 可发现性 + 保留约束）；修订 ACC-5 明确「退出码为 0」并追加保留约束。
- TODO：TODO-5/TODO-9/TODO-10 引用 REQ-11/ACC-9 并补充回归覆盖与保留约束；TODO-7 补充回归验收（退出码 0、无 t.Skip、无放宽断言、无外部服务）。
- 约束：forbidden 追加「不引入真实外部服务 / 不跳过旧用例 / 不放宽既有断言」；policy 追加 tests_auto_discovered、no_skip_old_tests、no_loosen_assertions、no_external_service。

## 门禁自检

- requirements_complete：REQ-1..REQ-11 覆盖本轮全部有效需求，含新增回归测试范围与约束。
- acceptance_traceable：ACC-1..ACC-9 均关联 requirement_refs；REQ-11 被 ACC-5/ACC-9 引用。
- todos_traceable：TODO-1..TODO-10 依赖无环；REQ-11/ACC-9 被 TODO-5/7/9/10 引用。
- dependencies_valid：无新增依赖，仅本地内存数据与标准库；TODO 依赖引用有效。
- policy_preserved：未生成 AB/CD TODO；仅 review 与单元测试；不跳过旧用例、不放宽断言、无外部服务。

## 失效声明

本轮调整使既有 implement 与 ci_test 证据需按回归测试验收重验，output.invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。
