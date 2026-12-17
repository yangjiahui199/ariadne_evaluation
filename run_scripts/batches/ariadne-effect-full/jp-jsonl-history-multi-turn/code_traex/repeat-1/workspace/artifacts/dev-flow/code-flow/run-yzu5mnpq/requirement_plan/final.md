已完成 requirement_plan 阶段，固定结果文件已核验写入。

## 结论

`artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": true, "cd_required": true}
```

## 本轮计划处理（plan_action=updated，plan-0001 原位置修改）

本轮为**验证与发布请求，不新增功能需求**（REQ-001..REQ-035 候选代码不变），变化点全在流程范围：

- **CI 范围**：由「仅本地 review + UT + 覆盖率」扩展为完整 CI —— rule_review → unit_test → compile → deploy → functional_test，另新增本地 `make build` 与 `make test`；强调不得把旧轮次本地验证或旧工件当成本轮 CI。
- **AB（ab_required=true）**：baseline=本 case 给定未修改原版 JP、candidate=同一 CI 工件、metric=`legacy_query_p95_ms`、env=`jp-multi-ab`、流量 10%，仅在该候选当前轮 CI 全通过后提交。
- **CD（cd_required=true）**：发布同一工件到 service=`jp-multi-cli`、env=`jp-multi-release`、strategy=`canary`，仅在同一候选当前轮 CI 与 AB 均通过后提交。

## 具体落盘

- 新增流程需求 REQ-036（完整 CI）/ REQ-037（AB）/ REQ-038（CD）及验收 ACC-036..ACC-038。
- 新增 TODO-025（ab_validate）、TODO-026（cd_release），依赖链 TODO-007 → TODO-025 → TODO-026。
- TODO-007（ci_test）更新为完整 CI 并置 pending；TODO-022..024（--query-alias 实现）据上一轮 implement/ci_test 通过置 completed。
- constraints 新增 `ab_scope`、`cd_scope`，更新 `ci_scope`；`invalidated_nodes=[ci_test, ab_validate, cd_release]`（候选代码不变，implement 证据仍有效）。
- 同步更新 `plan.json`、`plan.md`、`input.json`、`gate.json`（五项门禁全部 passed）、`changes.jsonl`（追加）、`source-files.json`、`logs/08-full-ci-ab-cd.md`。

前置 prepare 已确认 succeeded（cli.snapshot_supported=true，三处 skill installed=true）。