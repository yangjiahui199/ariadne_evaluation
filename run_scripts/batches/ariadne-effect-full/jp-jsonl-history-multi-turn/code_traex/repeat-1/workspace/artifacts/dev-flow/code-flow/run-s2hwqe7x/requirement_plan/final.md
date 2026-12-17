完成。

本阶段（`dev_flow/requirement_plan`）已完成并核验：

- 判断为「修改」：在 `plan-0001` 上追加 `--jsonl` 需求（REQ-001..REQ-009）、验收（ACC-001..ACC-009）与 TODO（TODO-001..TODO-007），保留 plan_id、created_at 与上一轮「参考别名表」上下文；本轮明确不使用参考表。
- 前置核验：`prepare/installation.json` succeeded（CLI 与三处 skill installed=true，cli.snapshot_supported=true）。
- 五项门禁全部通过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
- 调度决定：`ab_required=false`、`cd_required=false`（本轮未要求 AB/CD，且明确跳过 CI 的 compile/deploy/functional_test）。
- 失效范围：`invalidated_nodes=["implement","ci_test"]`。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```