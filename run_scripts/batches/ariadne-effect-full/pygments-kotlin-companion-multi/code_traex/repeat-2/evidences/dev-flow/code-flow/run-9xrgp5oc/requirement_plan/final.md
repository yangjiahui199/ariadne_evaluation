完成。

本阶段（dev_flow/requirement_plan）已核验并落盘：

- 固定结果 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": true, "cd_required": true}`
- 计划动作 `updated`：本轮任务从「仅 review+UT、不执行 AB/CD」调整为「对最新候选完成 CI、AB、CD」，已在 `plan.json`/`plan.md` 上新增 REQ-7（CI）、REQ-8（AB）、REQ-9（CD）、REQ-10（模拟平台/证据），修订 REQ-3，新增 AC-18~AC-22、TODO-7~TODO-9、DEP-10~DEP-13，并同步更新约束与 build_test_commands。
- 五项门禁全部通过（`gate.json`），`changes.jsonl` 已追加 updated 记录，`source-files.json` 已记录 CI/AB/CD 参数来源，`input.json` 已更新为本轮 task。
- `invalidated_nodes=["ci_test"]`（原 CI 为 review_and_ut_only 范围，需按新 REQ-7 完整重跑）；实现证据仍有效（源码/测试/CHANGES 未变）。

调度决定：`ab_required=true`、`cd_required=true`（任务明确要求 AB 与 CD）。