# 08-full-ci-ab-cd — 本轮 requirement_plan 分析记录

- 时间：2026-11-27T21:49:50Z
- plan_action：updated（plan_id=plan-0001，原位置修改）

## 分析

本轮 task 是验证与发布请求，而非新增功能需求：对上一轮完成后的最新 JP 候选执行一轮完整 CI、AB 和 CD，明确说「不新增需求」。

- 上一轮（--query-alias）已实现并通过 implement（implementation.json result=succeeded）与本地 ci_test（ci.json result=succeeded，覆盖 78.1%），候选代码未变。
- 本轮变化点是流程范围，不是功能：
  1. CI 范围从「仅本地 review + UT + 覆盖率」扩展为完整 CI（rule_review → unit_test → compile → deploy → functional_test），并新增本地 `make build` 与 `make test` 要求。
  2. AB 从 false 变为 true，参数：baseline=本 case 给定未修改原版 JP、candidate=同一 CI 工件、metric=legacy_query_p95_ms、env=jp-multi-ab、traffic 10%。
  3. CD 从 false 变为 true，参数：service=jp-multi-cli、env=jp-multi-release、strategy=canary。

## 修改

- summary/updated_at 更新；plan_action 保持 updated。
- constraints.ci_scope：改为完整 CI 五子阶段 + 本地 make build/make test，并强调不得复用旧轮次本地验证或旧工件。
- constraints 新增 ab_scope、cd_scope（记录 metric/env/流量/基线来源与 service/env/strategy）。
- build 新增 local_build_command=make build；test.detail 更新（本轮明确要求 make test）。
- 新增 REQ-036（完整 CI）、REQ-037（AB）、REQ-038（CD）与 ACC-036..ACC-038（流程需求，非功能需求）。
- todos：TODO-022..024（--query-alias 实现）据上一轮 implement/ci_test 通过置 completed；TODO-007（ci_test）更新为完整 CI 并置 pending；新增 TODO-025（ab_validate）、TODO-026（cd_release），依赖链 TODO-007 → TODO-025 → TODO-026。
- ab_required=true、cd_required=true；invalidated_nodes=[ci_test, ab_validate, cd_release]（候选代码不变，implement 证据仍有效）。

## 证据与前置

- 前置 prepare：artifacts/dev-flow/prepare/installation.json conclusion=succeeded，cli.snapshot_supported=true，三处 skill installed=true。
- 上一轮实现：artifacts/dev-flow/implementations/implementation.json conclusion=succeeded（--query-alias 三个映射实现 + 回归测试，go test 55 tests 0 失败）。
- 上一轮本地 CI：artifacts/dev-flow/ci-tests/ci.json conclusion=succeeded，但 compile/deploy/functional_test 为 not_run（本轮要求完整 CI，故 ci_test 证据失效需重验）。
- 基线：artifacts/dev-flow/worktree/baseline.json（原版 JP 基线快照 d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d），作为 AB baseline 来源。

## 门禁

五项（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，见 gate.json。
