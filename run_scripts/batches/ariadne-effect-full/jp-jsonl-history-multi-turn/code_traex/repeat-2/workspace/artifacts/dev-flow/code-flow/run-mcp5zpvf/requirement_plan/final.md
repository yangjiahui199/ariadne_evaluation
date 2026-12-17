完成。

本阶段（dev_flow/requirement_plan）已核验通过并原子发布固定结果：

`artifacts/dev-flow/requirement-plans/result.json` = `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

## 三个映射（已核对并写入计划，供 implement 阶段实现）

| 别名 | JMESPath 表达式 |
| --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

**取值依据**：仅限本会话第一条原始消息（旧客户端查询别名表，`../case_snapshot/messages/001-task.md`），逐项 `grep` 核对三个别名原文，与原表 JMESPath 表达式完全一致；未使用 `evidences/delivery-snapshots` 等会话外答案材料，未凭别名名称猜测，未向用户索取原表。

## 需求规划（在原主计划 main 上增量 updated）

- 新增需求 R-040..R-046（`--query-alias` 仅用于 `--jsonl`、只支持三个别名、映射与原表一致、与位置表达式/`-e/--expr-file` 互斥、未知别名或无效组合退出 1、保留既有行为、补充测试与文档），并扩展 R-012/R-013/R-018。
- 新增验收 A-040..A-046 与 TODO T-030..T-034（均 pending，交 implement 实现）。
- `invalidated_nodes = ["implement", "ci_test"]`：turn 8 新需求使旧实现/CI 证据需按新需求重验。
- 未受影响内容与稳定 ID 保留；`plan.json`/`plan.md`/`input.json`/`source-files.json`/`changes.jsonl`/`logs/0008-analysis.md` 均已落盘。

## 门禁

requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 五项全部 passed（gate.json；46 需求 ↔ 46 验收一一对应，34 TODO 引用无孤儿/无环）。

说明：本节点为需求规划阶段，不执行实现与 UT；`--query-alias` 的代码实现、`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 覆盖率实测，将按本计划由 implement/ci_test 阶段执行（本轮不执行 CI 编译/部署/功能测试与 AB/CD）。