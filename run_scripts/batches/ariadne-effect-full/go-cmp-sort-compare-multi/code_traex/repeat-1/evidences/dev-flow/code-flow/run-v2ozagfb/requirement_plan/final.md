完成。

本轮 `requirement_plan` 阶段已核验并落盘：

- 将本次任务（`SortMaps` 使用同一三路比较约定）作为需求调整，在原 `plan.json` 上原地 `updated`，保留 `req-1..req-4`、`acc-1..acc-7`、`todo-1..todo-3`、`dep-1..dep-3` 的稳定 ID，并新增：
  - `req-5`：SortMaps 接受 `func(T,T) int` 三路比较并按键 K 排序（复用已就绪的 `function.Compare`），保留 `func(T,T) bool` 调用方；
  - `req-6`：不改变 map 展平契约（`map[K]V → []struct{K, V}`），确保后续 `cmp.Comparer` 能比较键 K；
  - 对应 `acc-8..acc-12`、`todo-5/todo-6`、`dep-4/dep-5`，并更新 `todo-4` 覆盖本轮全部变更。
- 五项门禁全部通过（`gate.json` overall=passed）。
- 已同步更新 `plan.md`、`input.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`。
- 调度决定：任务明确只做 review + UT，不做 AB/CD，故 `ab_required=false`、`cd_required=false`。

固定结果文件已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```