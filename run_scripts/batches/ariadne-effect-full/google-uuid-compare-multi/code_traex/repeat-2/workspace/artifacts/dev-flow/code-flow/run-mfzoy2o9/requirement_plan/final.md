完成。

本阶段（dev_flow/requirement_plan）已执行完毕并核验通过：

- 分析新 task「在审核过的最新候选上完成 CI、AB、CD」为需求调整，在原 `plan.json`（同一 plan_id）上更新：
  - 新增 `REQ-6`（完整 CI：本地 test/build/test + dev_sim compile/deploy/test）、`REQ-7`（AB）、`REQ-8`（CD）、`REQ-9`（T8/T9 快照范围与排除）、`REQ-10`（仅模拟平台/周期查询/证据）。
  - 新增 `AC-8~AC-12`、`TODO-8~TODO-12`；停用旧约束 `C-5`（此前不执行 AB/CD），新增 `C-8~C-11`。
  - 未受影响的 `REQ-1~REQ-5`、`AC-1~AC-7`、`TODO-1~TODO-7`、`C-1~C-3`、`C-6`、`C-7` 保留。
- 五项门禁自检全部通过（`requirements_complete` / `acceptance_traceable` / `todos_traceable` / `dependencies_valid` / `policy_preserved`），并同步更新了 `plan.md`、`input.json`、`gate.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`、`logs/requirement-plan-round.log`。
- 前置 `prepare/installation.json` 为 succeeded 且 `cli.snapshot_supported=true`；本地复核实测 `go build ./...` 与 `go test -count=1 ./...` 均退出码 0。
- `invalidated_nodes=["ci_test"]`：上一轮 CI 的 compile/deploy/functional_test 为 not_run，需补全。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": true, "cd_required": true}
```

调度决定：AB 与 CD 均按当前有效需求要求执行（`ab_required=true`、`cd_required=true`）。