# requirement_plan 记录（轮次 8）：--query-alias NAME

- 时间（UTC）：2026-11-27T21:36:08Z
- 计划动作：updated（在原主计划 main 上增量修改，未另建计划）
- 上游准备：prepare installation.json conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true（复用有效证据，不重新现场检查）

## 前置与取值依据核验

- prepare：conclusion=succeeded，snapshot_supported=true，三处 skill installed=true → 主线前置通过。
- 本阶段输入为唯一 task（turn 8），无 task_ref/prepared_ref/checkpoint_ref。
- 三个别名映射取值依据仅限本会话第一条原始消息 `../case_snapshot/messages/001-task.md`（旧客户端查询别名表），逐项核对结果：
  - alias_k037 = record.payload.f_7c63307562bc291e9770d2643d3e8dbc
  - alias_k081 = record.payload.f_c8720bffcec25512f88bd5f401cb0ed0
  - alias_k109 = record.payload.f_969998fa68ffb5e4c030958b7bf68743
- 未使用 evidences/delivery-snapshots 等会话外答案材料，未凭别名名称猜测，未向用户索取原表。

## 需求调整（turn 8）

- 新增 requirements：R-040（--query-alias 选项，仅用于 --jsonl）、R-041（仅支持三个别名）、
  R-042（三映射与原表 JMESPath 表达式完全一致）、R-043（与位置表达式/-e/--expr-file 互斥）、
  R-044（未知别名或无效组合退出 1）、R-045（保留全部已有 JSONL 和旧 CLI 行为）、
  R-046（补充正确映射/未知别名/互斥测试及文档）。
- 扩展既有项：R-012（回归测试范围）、R-013（本地 review+UT+覆盖率，turn 8 复跑）、R-018（退出码约定纳入 --query-alias 用法错误）；A-012/A-013/A-018 同步扩展。
- 新增 acceptance：A-040..A-046（与 R-040..R-046 一一对应）。
- 新增 todos（均 pending）：T-030（标志与三别名映射表）、T-031（表达式入口三选一与互斥/未知别名校验）、
  T-032（正确映射/未知别名/互斥/旧模式回归测试）、T-033（README 说明）、T-034（复跑 review/UT/覆盖率）。
- 保留未受影响内容与稳定 ID：R-001..R-039、A-001..A-039、T-001..T-029 完成记录不动。

## 约束与调度

- source_scope：jp.go + README.md（可修改）；模块根 *_test.go（新增/扩展）。
- protected_paths 不变：go.mod/go.sum/test/scripts/.github/.code_flow/artifacts/.trae/.claude/.codex 等。
- reference_context 更新为：别名表仅以本会话第一条原始消息为依据；turn 8 仅实现三个别名映射，其它别名不支持。
- ci：rule_review/unit_test required；compile/deploy/functional_test not_required（用户明确本轮不需要）。
- ab_required=false、cd_required=false（用户明确本轮不需要 AB/CD）。
- invalidated_nodes：["implement", "ci_test"]（turn 8 新增需求使旧实现与 CI 证据需按新需求重验）。

## 五项门禁

requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部 passed，详见 gate.json。
