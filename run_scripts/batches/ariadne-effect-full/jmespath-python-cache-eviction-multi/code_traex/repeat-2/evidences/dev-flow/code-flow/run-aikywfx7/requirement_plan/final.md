完成

已确认第 5 条补充验收信息（淘汰竞争可用小固定缓存 + 可控 mapping 确定性重现，不依赖脆弱的线程定时）并落盘：

- `result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`
- 计划按 `updated` 更新：细化 `acc-cache-eviction-no-error`、新增 `acc-cache-eviction-deterministic-repro`、更新 `todo-eviction-race-tests`/`todo-eviction-race-graceful`，`invalidated_nodes=["implement","ci_test"]`。
- 本条仅提供验收信息，不修改代码、不执行平台任务，AB/CD 均为 false。