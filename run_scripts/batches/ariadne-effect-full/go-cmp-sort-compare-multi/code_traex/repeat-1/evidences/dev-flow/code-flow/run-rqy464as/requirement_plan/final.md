已完成 `dev_flow/requirement_plan` 阶段。

**本轮处理**：当前 task 为「新增本需求的自动化回归」——在既有 SortSlices/SortMaps 三路比较扩展（req-1..req-8）之上，新增回归要求：两种选项接受 `func(T,T) int`、旧 `func(T,T) bool` 兼容、非法签名拒绝，且回归须由 `go test -count=1 ./...` 实际发现并运行、不跳过旧用例、不放松断言、不使用真实外部服务。

**计划更新（同一 plan.json 原地修改，plan_action=updated）**：
- 新增 `req-9` + `acc-18/19/20`，约束新增 `regression_test`。
- `todo-3/6/7` 补充 req-9 与回归可发现性/不跳过/不放松/不用外部服务约束；未新增重复 TODO。
- `invalidated_nodes = ["implement", "ci_test"]`（回归与 go test 需重验）。
- 保留 req-1..req-8、acc-1..acc-17 及全部稳定 ID 与依赖。

**五项门禁**：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部通过，已写入 `gate.json`。

**调度决定**：`ab_required=false`、`cd_required=false`（task 明确不做 AB/CD）。

**固定结果已落盘** `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

业务主产物（plan.json、plan.md、input.json、gate.json、source-files.json、changes.jsonl、logs/analysis.log）均已同步更新并校验为合法 JSON。