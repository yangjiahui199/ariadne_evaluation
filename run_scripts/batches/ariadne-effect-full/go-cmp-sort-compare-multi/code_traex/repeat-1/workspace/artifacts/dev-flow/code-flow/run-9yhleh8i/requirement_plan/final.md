已完成 requirement_plan 阶段。

本轮任务为在既有 SortSlices/SortMaps 三路比较/输入校验/兼容性约定/自动化回归需求之上，新增公开 GoDoc 文档要求。判定为需求调整（update），在原 plan.json 上原地追加：

- 新增 `req-10`（更新 sort.go 公开 GoDoc：新行为、边界与兼容例子，两种签名、负值方向、切片稳定性、map 全序说明正确，只改说明不改功能）
- 新增 `acc-21..acc-25`、`todo-8`（文档更新）、`dep-9`（todo-8→todo-4）、约束 `doc_update`
- 同步更新 summary、todo-4、plan.md、gate.json、input.json、source-files.json、changes.jsonl、logs/analysis.log

五项门禁自检全部通过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），所有产物 JSON 校验通过，无悬空引用。

调度决定：`ab_required=false`、`cd_required=false`（需求明确只做 review 和 UT，不做 AB/CD）。

已原子写入固定结果 `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```