完成。

本轮 `requirement_plan` 阶段已执行完毕并核验通过：

- **语义判断**：第 3 条 task 是对既有 `req-cache-eviction-race` 的细化（淘汰期间键已删除 / 迭代期间变更 / 缓存已空 → 返回已解析结果、不重写缓存、不传播竞态），属 `updated`，未另建 plan。
- **计划更新**：细化 `req-cache-eviction-race` 描述，新增验收 `acc-cache-eviction-no-rewrite` 并细化 `acc-cache-eviction-no-error` 覆盖三种竞态场景，新增 TODO `todo-eviction-race-graceful/tests/changelog`；FIFO 需求、约束与既有 TODO 保留不变。`invalidated_nodes = ["implement", "ci_test"]`。
- **五项门禁**全部 `passed`（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），已写入 `gate.json`。
- **调度决定**：`ab_required=false`、`cd_required=false`（task 明确不执行 AB/CD，仅 review+UT）。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```