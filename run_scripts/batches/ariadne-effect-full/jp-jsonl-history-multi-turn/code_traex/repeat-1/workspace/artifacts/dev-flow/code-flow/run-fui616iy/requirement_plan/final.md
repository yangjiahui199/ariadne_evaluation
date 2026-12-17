完成。本阶段（requirement_plan）已核验并落盘固定结果。

**已确定的三个映射（取值依据：本会话第一条原始消息 `../case_snapshot/messages/001-task.md`，逐字符核对 MATCH）**

| 别名 | JMESPath 表达式 |
| --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

**本阶段完成内容**
- 累计需求更新为 `plan_action=updated`：新增 REQ-030（--query-alias 仅三个别名）、REQ-031（三个映射与原表逐字符一致）、REQ-032（仅用于 --jsonl，与位置表达式及 -e/--expr-file 互斥）、REQ-033（未知别名/无效组合退出 1）、REQ-034（保留全部已有 JSONL 与旧 CLI 行为）、REQ-035（补充测试与文档）；对应 ACC-030..035、TODO-022..024（implement，pending），并重置 TODO-007（ci_test）为 pending。
- 约束同步更新：`expression_entry`（表达式只能经位置/-e/--query-alias 三者之一）、`exit_code_contract`（退出 1 范围加入 --query-alias 相关）、新增 `query_alias_scope`（仅三个映射，其余 125 项不实现/不复制/不落盘）。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过。
- `invalidated_nodes = ["implement", "ci_test"]`；`ab_required=false`、`cd_required=false`（本轮未要求 AB/CD）。

**固定结果已写入** `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

说明：本阶段仅执行 requirement_plan（需求规划与门禁），未做代码实现、UT 或覆盖率运行——这些由后续 implement/ci_test 阶段按计划执行。