完成。

本阶段（requirement_plan）已按 task#6 更新需求计划并发布固定结果。

**处理结论**：task#6 为「修改」原计划（新增自动化回归需求 + 测试完整性约束），plan_action=`updated`，invalidated_nodes=`["implement","ci_test"]`。

**计划变更**：
- 新增需求 `REQ-IMPL-011`（为 `Decode from struct to map` 新增可由 `go test -count=1 ./...` 实际发现运行的自动化回归，覆盖嵌套标签/squash/显式 TagName/nil·时间叶值）与 `REQ-POLICY-012`（不跳过/删除旧用例、不放松断言、不用真实外部服务）。
- 新增验收 `AC-014`/`AC-015`、TODO `TODO-IMPL-009`，并在 forbidden 约束中补入三项测试完整性禁止事项；`REQ-VERIFY-006` 来源追加 task#6。
- 五项门禁全部 `passed`（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），已核验所有 active 需求均有验收、TODO 的 requirement_ids 均有效。

**调度决定**：task#6 明确「只需要 review 和 UT，不执行模拟编译、部署、功能测试、AB 或 CD」，故 `ab_required=false`、`cd_required=false`。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```