requirement_plan 阶段已完成并落盘。

**本轮处理（plan_action=updated，修改原计划）**
- 判定：task「新增本需求的自动化回归」相对既有 REQ-1~REQ-11 是需求/约束调整（把「补充单元测试」正式化为「可由 `go test -count=1 ./...` 发现并运行的自动化回归」，并新增「不跳过旧用例、不放松断言、不用真实外部服务」约束）。
- plan.json/plan.md 追加：REQ-12、ACC-13、TODO-12；约束新增 `regression_discoverable`、`no_skip_relax_external`；TODO-4/TODO-5 依赖扩展加入 TODO-12，TODO-12 依赖 TODO-1；`invalidated_nodes=["implement"]`。
- 同步更新：input.json（本轮 task）、gate.json（五项全 passed）、changes.jsonl（追加一条）、logs/analysis.md（追加本轮记录）、source-files.json（本轮佐证读取）。

**五项门禁**：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 均 passed。

**本地佐证（只读核验，不改代码）**：`go test -count=1 ./...` 退出码 0；`go test -list` 可见 7 个 struct→map 回归用例（嵌套标签单层/多层、squash、显式 TagName、nil/时间叶值），均为 TestXxx、无 t.Skip、无外部服务。

**固定结果** `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

AB/CD 均为 false（任务明确「不执行 AB/CD」）。完成。