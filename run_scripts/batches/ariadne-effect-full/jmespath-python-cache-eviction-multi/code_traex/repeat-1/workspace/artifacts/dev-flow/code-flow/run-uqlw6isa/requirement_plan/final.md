完成。

本轮 requirement_plan 阶段已完成并核验通过：

- 识别当前 task 为第 3 条需求（细化淘汰竞争），在既有计划 `plan.json` 上增量更新（`plan_action=updated`，未另建 plan ID）。
- 将 `req-cache-eviction-race` 细化为三类竞态（键已删除 / 迭代期间变更 / 缓存已空）下：返回已解析结果、不写缓存、不传播竞态；新增 4 条验收并更新 `todo-fix-cache-eviction`；保留 seq 2 的 FIFO 需求与验收/TODO 不受影响。
- 因现有实现 `pop(key, None)` 未覆盖空缓存 StopIteration 与“竞态不写缓存”，标记 `invalidated_nodes=["implement","ci_test"]`。
- 五项门禁全部 passed（`gate.json`），业务产物 `plan.md`、`changes.jsonl`、`source-files.json`、`logs/analysis.md` 均已落盘。
- 调度决定：用户未要求 AB/CD → `ab_required=false`、`cd_required=false`。

固定结果文件已写入并校验通过：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

（本阶段只做需求计划与门禁；代码 review 与 `python3 -m unittest tests.test_parser tests.test_search` 属于后续 implement 节点的验收范围，已在 TODO 中记录。）