完成。

requirement_plan 阶段已执行并核验通过，固定结果文件 `artifacts/dev-flow/requirement-plans/result.json` 已写入：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

本轮工作摘要（作为当前阶段的业务产物，均已落盘）：

- **语义判断**：本轮 task 是对已有 `--jsonl` 需求的补充（增加 `--on-error=stop|skip`），在原 `plan-0001` 上做 **updated**，未另建计划。
- **需求更新**：保留先前有效需求 REQ-001..REQ-005、REQ-007、REQ-008、REQ-009；细化 REQ-006 为「记录错误判定与物理行号报告」；新增 REQ-010（`--on-error=stop|skip` 默认 stop）、REQ-011（stop 语义）、REQ-012（skip 语义）、REQ-013（退出码契约 0/1/2/3），并对应新增 ACC-010..ACC-013。
- **TODO 更新**：保留已完成的 TODO-001..004、006 为 completed；受影响/新增的 TODO-005、TODO-008、TODO-009、TODO-010 及 TODO-007（ci_test）置为 pending，依赖链无环。
- **五项门禁全部 passed**：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved（`gate.json` 已更新并程序化校验无悬空映射、无环）。
- **调度决定**：ab_required=false、cd_required=false（任务明确不执行 AB/CD，且不执行 CI 的 compile/deploy/functional_test）。
- 其余业务产物同步更新：`input.json`（本次 task 原文）、`plan.json`、`plan.md`、`source-files.json`、`changes.jsonl`（追加一条 updated）、`logs/02-update-on-error.md`。

前置 prepare 门禁已确认 succeeded（installation.json 全 true，cli.snapshot_supported=true）。