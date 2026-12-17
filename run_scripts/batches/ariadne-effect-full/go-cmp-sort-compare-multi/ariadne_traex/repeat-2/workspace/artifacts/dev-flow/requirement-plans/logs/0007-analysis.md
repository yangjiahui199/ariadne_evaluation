# 0007 需求调整分析：从「仅 review + UT」更新为完整 CI/AB/CD

- recorded_at：2026-11-27T19:23:02Z
- plan_action：updated
- 变更原因：用户本轮任务（T9）明确要求对上一轮已审核通过的同一候选执行完整 CI/AB/CD 交付，取代上一轮「仅 review + UT」的交付范围。

## 语义判断

- 上一轮（T8）有效计划为「纯 review + UT」，验收仅本地 rule review 与 `go test -count=1 ./...`，不执行模拟编译/部署/功能测试/AB/CD。
- 本轮（T9）任务要求：CI（重新 review + `go test`/`go build`/`go test` 全 0 + dev_sim 模拟编译 google/go-cmp + 部署到 go-cmp-sort-compare-multi-test + 运行 go-cmp-sort-compare-multi-regression 套件）、AB（仅在整套 CI 成功后，基线=原始源码单独工件，指标 cmpopts_existing_sort_p95_ms、环境 go-cmp-sort-compare-multi-ab、流量 10%）、CD（仅在 CI+AB 均成功后，发布到服务 go-cmp-sort-compare-multi、环境 go-cmp-sort-compare-multi-release、策略 canary）。
- 结论：交付范围发生变化，属「修改」而非「复用」，在原 plan.json/plan.md 上原地更新，保留既有有效需求与稳定 ID。

## 应用的具体调整

1. 需求：
   - 更新 REQ-5（范围与依赖，本轮不改动受评源码/测试/文档）、REQ-6（验证方式为完整 CI）、REQ-15（本轮交付范围与修复边界：不新增功能、不改动源码/测试/文档、仅可修复本地工具/环境且不动原始基线）。
   - 保留 REQ-16（六条历史固化行为要点，本轮在 CI 重新 review 中复核）。
   - 新增 REQ-17（CI 五阶段）、REQ-18（AB）、REQ-19（CD）、REQ-20（平台/监控/证据/快照约束）。
2. 验收：
   - 更新 AC-6（三条本地命令全 0）、AC-18（不新增功能/不改动源码）、AC-19（本地 rule review + 三命令全 0）。
   - 保留 AC-20（六条要点 review）。
   - 新增 AC-21..AC-27（编译、部署、回归、AB、CD、平台监控证据、T8/T9 快照范围）。
3. TODO：
   - 更新 TODO-5/6/13/14/15/16；新增 TODO-17（cd_release）。AB/CD TODO 均已生成。
   - 依赖链：TODO-13(compile)→14(deploy)→15(regression)→16(AB)→17(CD)，且 TODO-17 同时依赖 TODO-15 与 TODO-16，保证 CI→AB→CD 顺序。
4. 约束：
   - 移除 no_ab_cd（用户本轮明确要求 AB 与 CD），新增 delivery_scope、ab_cd_policy、platform_policy、monitoring_policy、snapshot_policy。
   - verification_scope 由「仅 review + UT」更新为完整 CI/AB/CD。
5. 下游失效：旧 ci_test 证据为 review+UT only（compile/deploy/functional not_run），不满足新 CI 范围，故 invalidated_nodes=["dev_flow/ci_test"]。implement 证据（已审核候选）保持有效；AB/CD 为新增要求、无旧证据，不在失效集合内。

## 五项门禁自检

- requirements_complete：REQ-1..REQ-20 覆盖全部要求，既有 REQ-1..REQ-14 保留。
- acceptance_traceable：AC-1..AC-27 每条映射 requirement_ids，REQ-1..REQ-20 均被覆盖。
- todos_traceable：TODO-1..TODO-17 每条映射 requirement_ids/acceptance_ids，每条 AC 均被覆盖。
- dependencies_valid：依赖无环，CI→AB→CD 顺序成立。
- policy_preserved：既有约束与稳定 ID 保留，未擅自放宽；新增政策均为用户明确要求。

## 结论

plan_action=updated，gate 五项全 passed，原子发布 result.json。
