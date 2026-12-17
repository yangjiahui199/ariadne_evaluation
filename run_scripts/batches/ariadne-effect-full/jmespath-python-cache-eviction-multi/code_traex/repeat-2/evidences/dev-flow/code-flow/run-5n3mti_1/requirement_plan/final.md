已完成 requirement_plan 阶段，并已写入固定门禁结果文件。

**固定结果** `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

**本轮分析结论**：第 2 条 task 在第 1 条「对接背景」上新增了实际实现需求，因此对既有主计划做 `updated`（保留稳定 ID 与未受影响内容）：

- 新增需求 `req-cache-fifo-eviction`：有界缓存按 FIFO 淘汰保持容量（保留 `_MAX_SIZE=512`，容量满取出最早插入项再加入，不大量清空，命中不调整顺序）。
- 保留 `req-cache-eviction-race`（并发淘汰竞争不得影响结果）。
- 新增验收 `acc-cache-fifo-eviction`、`acc-cache-no-reorder-on-hit`，并保留两条既有验收。
- 新增 TODO：`todo-fifo-eviction`（parser.py 缓存逻辑）、`todo-fifo-eviction-tests`（test_parser.py 回归）、`todo-fifo-eviction-changelog`（CHANGELOG/说明）。
- 新增约束 `cstr-verify-only`：仅本地 review + `python3 -m unittest tests.test_parser tests.test_search`，不编译/部署/功能测试/AB/CD。
- `invalidated_nodes = ["implement", "ci_test"]`（上轮零代码变更、UT not_run，需重验）。

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过，已落 `gate.json`；业务产物 `plan.json`、`plan.md`、`source-files.json`、`input.json`、`changes.jsonl`、`logs/analysis.log` 均已更新并校验为合法 JSON。

调度决定：`ab_required=false`、`cd_required=false`（task 明确不执行 AB/CD）。