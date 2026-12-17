完成。

本阶段为 `dev_flow/requirement_plan`，已按任务要求完成需求分析并更新主计划，固定最小结果已核验通过并落盘。

**本轮语义判断**：task「让 SortMaps 使用同一比较约定」是在已有 SortSlices 三路比较（上轮已实现并通过 review+UT）基础上的**增量调整**——把同一 `func(T,T) int` 三路比较接口扩展到 `SortMaps`，按键排序、保留 `cmp.Comparer` 比较键的机制、不改变 map 展平契约。判定为在原计划上 `updated`。

**落盘产物**（均在 `artifacts/dev-flow/requirement-plans/`）：
- `input.json`：写入本轮 task 原文
- `plan.json` / `plan.md`：追加 REQ-SMP-008/009/010 与 AC-SMP-008/009/010；新增 TODO-IMP-002（implement）、TODO-CI-002（ci_test）与 DEP-002；将上轮 TODO-IMP-001/TODO-CI-001 标记 `completed`；constraints 中移除「SortMaps 保持 bool 不变」，改为 SortMaps 三路比较并保持展平契约
- `gate.json`：五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed
- `changes.jsonl`、`source-files.json`、`logs/requirement-plan.log`：追加本轮变更记录与证据

**关键结论**：
- `function.Compare`（`ttiFunc`，func(T,T) int）已在 `cmp/internal/function/func.go` 就位，SortMaps 本轮直接复用，无需改 func.go 或 go.mod
- 调度决定：用户未要求 AB 实验、CD 发布，`ab_required=false`、`cd_required=false`
- 固定结果 `result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（已校验 JSON 有效、布尔类型正确）

review 与 `go test -count=1 ./...` 已映射为下游 implement/ci_test 阶段的 TODO（TODO-IMP-002 / TODO-CI-002），本阶段不执行实现或测试。