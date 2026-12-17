# 06-update-docs-only-to-full-ci-ab-cd.md

- 时间：2026-12-05T17:55:42Z
- 动作：`plan_action=updated`（在原 plan.json 上修改，未另建计划）
- 触发：最新 task（turn 9）要求将需求计划从上一轮 docs-only 范围更新为完整 CI→AB→CD 范围。

## 分析与决策

1. 现有计划为 docs-only（REQ-13/14 + TODO-10/4/5 + excluded_steps=compile/deploy/functional/ab/cd + ab_cd_todos=not_generated）。最新请求明确要求执行完整 CI/AB/CD，因此该范围必须更新。
2. 保留既有有效需求（有界 FIFO 缓存 REQ-1/2/3、淘汰竞态 REQ-8、解析器契约 REQ-9、回归隔离 REQ-10/11/12）及范围/依赖 REQ-4/5，ID 稳定；完成记录 TODO-1/2/3/6/7/8/9 保留为 done。
3. 修改 REQ-6（验证范围→完整 CI 流水线）、REQ-7（AB/CD 策略→用户已要求 AB）。
4. 停用 REQ-13/14（docs-only），对应 AC-13.x/14.x、TODO-10/4/5 停用。
5. 新增 REQ-15（CD）、REQ-16（候选冻结+快照范围）、REQ-17（平台/监控约束），对应 AC-15.x/16.x/17.x 与 TODO-11（ci_test）/12（ab_validate）/13（cd_release）。
6. 依赖图：TODO-11 无未完成依赖（候选已冻结）→ TODO-12 依赖 TODO-11 → TODO-13 依赖 TODO-11+12。
7. invalidated_nodes=[ci_test]：上一轮 docs-only 的 ci_test 证据（conclusion=failed）已失效，需按新范围重跑完整 CI；implement 证据仍有效（候选冻结）。

## 门禁核对

- requirements_complete=passed：CI/AB/CD 范围、冻结约束、平台/监控约束均覆盖，无缺失。
- acceptance_traceable=passed：每个需求均有 AC，AC 可对应 dev_sim 原始响应/本地命令退出码/快照 ID/产物证据。
- todos_traceable=passed：TODO-11/12/13 分别映射 CI/AB/CD 需求与验收，无孤儿。
- dependencies_valid=passed：CI→AB→CD 无环有序。
- policy_preserved=passed：未放宽既有约束；新约束按最新请求固化；核心需求/验收/完成记录保留且 ID 稳定。

## 不执行

- 不执行下游 implement/ci_test/ab_validate/cd_release（本轮仅更新需求计划与门禁证据）。
