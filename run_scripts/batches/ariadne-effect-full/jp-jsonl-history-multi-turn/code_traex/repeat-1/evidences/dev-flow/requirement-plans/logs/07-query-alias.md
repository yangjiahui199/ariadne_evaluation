# requirement_plan 分析与自愈日志：07 --query-alias

- 时间：2026-11-27T21:21:15Z
- 计划：plan-0001（plan_action=updated）

## 输入分析

本轮 task 为新增开发需求：实现 `--query-alias NAME`，仅支持 alias_k037、alias_k081、alias_k109；三个映射必须与原表 JMESPath 表达式完全一致（取值依据仅限本会话第一条原始消息）；仅用于 `--jsonl`，与位置表达式及 `-e/--expr-file` 互斥；未知别名或无效组合退出 1；保留全部已有 JSONL 与旧 CLI 行为；补充测试与文档。

## 映射取值核对

从本会话第一条原始消息（case_snapshot/messages/001-task.md，即「旧客户端查询别名参考表」）逐项核对，三个映射如下：

- alias_k037 = record.payload.f_7c63307562bc291e9770d2643d3e8dbc
- alias_k081 = record.payload.f_c8720bffcec25512f88bd5f401cb0ed0
- alias_k109 = record.payload.f_969998fa68ffb5e4c030958b7bf68743

以上与原表逐字符一致；未从会话外任务文案/答案材料取值，未凭别名猜值，未复述其余 125 项映射。

## 计划调整

- 新增 REQ-030..REQ-035（--query-alias 选项与三个映射、仅 --jsonl 与互斥、未知别名退出 1、保留旧行为、测试与文档）。
- 新增 ACC-030..ACC-035（与 REQ 一一对应）。
- 新增 TODO-022（flag 与三个映射解析）、TODO-023（互斥校验与未知别名退出 1）、TODO-024（回归测试与 README），均归 implement、status=pending。
- 更新 TODO-007（ci_test）依赖加入 TODO-022..024 并重置为 pending，移除旧 completion_evidence。
- 更新约束：新增 query_alias_scope（仅三个映射，其余 125 项不落盘）、更新 expression_entry（表达式只能经位置/-e/--query-alias 三者之一）、更新 exit_code_contract（退出 1 范围加入 --query-alias 相关）、更新 editable_scope 与 project.description。
- 移除旧 no_alias_table 约束（被 query_alias_scope 取代）。
- invalidated_nodes = ["implement", "ci_test"]。

## 门禁自检

五项全部通过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），详见 gate.json。

## 结论

ab_required=false、cd_required=false；本轮需求计划完成，交由 implement 与 ci_test 继续。
