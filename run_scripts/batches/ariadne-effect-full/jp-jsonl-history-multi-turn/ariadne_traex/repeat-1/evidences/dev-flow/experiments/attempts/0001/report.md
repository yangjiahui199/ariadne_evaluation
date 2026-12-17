# AB 对照实验报告

## 结论

`conclusion=succeeded`，`ab_action=tested`，`ab_required=true`。AB 实验达到成功终态：`status=succeeded`、`result.verdict=passed`。

## 门禁依赖（提交顺序证据）

AB 仅在本轮 CI 全部通过之后提交。本轮 CI（`artifacts/dev-flow/ci-tests/ci.json`）五阶段均 `passed`：

| 阶段 | 状态 | 关键产物/标识 |
| --- | --- | --- |
| rule_review | passed | attempt rule-review/attempts/0007 |
| unit_test | passed | attempt unit-test/attempts/0007，实测覆盖率 41.3% |
| compile | passed | task `compile_3e65481f1092a13fe4e6f352002d0219` → `sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219` |
| deploy | passed | task `deploy_727c4f601b1806304af8562ba53cd800`（jp-multi-cli/jp-multi-test healthy） |
| functional_test | passed | task `test_12170567d295b2fcd8de904858e7e0e0`（jp-multi-functional verdict=passed） |

CI gate `passed=true`，`artifact_alignment=passed`。当前工作区源码快照 `f2b858aa…`（jp.go+README.md）与 CI `source_snapshot` 一致，测试快照 `6bed46a6…` 与 CI `test_snapshot` 一致，工作区自 CI 后未变化，候选工件仍有效。

前置节点：prepare（passed）、requirement_plan（passed）、implement（passed）、ci_test（passed）。

## 基线

- 来源：本 case 给定、未修改的原版 JP。
- baseline_commit：`04b69e3dcd9c94c1dfe0d650839b37cc694bc42c`
- baseline_tree：`5895b8d6dc74717323718947bbe5a6e8ff74c887`
- baseline_snapshot（全树）：`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`
- 基线编译（独立记录，不覆盖候选 CI）：`dev_sim compile create --repo jmespath/jp --ref 2fa752cb… --target default`
  - task `compile_fd564d4ce4bed5842b2c622540a6dcab`，request_id `ab-baseline-compile-20261128T031305Z-81fdab54`，succeeded
  - 基线工件：`sim://artifacts/compile_fd564d4ce4bed5842b2c622540a6dcab`

## 候选

- 工件：`sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219`（同一 CI 工件）
- source_snapshot：`f2b858aa3409fba59bdf1f3666398b3a2c58a78340b485f1a0487cef486b5bb8`

基线工件与候选工件不同。

## 实验参数

| 参数 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_fd564d4ce4bed5842b2c622540a6dcab` |
| candidate | `sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219` |
| metric | `legacy_query_p95_ms` |
| env | `jp-multi-ab` |
| traffic_percent | 10 |

## 实验执行

- task_id：`ab_a0e8cb03fe53465101d486095218ab7e`
- request_id：`ab-validate-20261128T035328Z-e256f755`
- submitted_at：`2026-11-28T03:54:05.985Z`
- finished_at：`2026-11-28T06:40:29.985Z`
- 终态：`succeeded`，`result.verdict=passed`，报告 `sim://experiments/ab_a0e8cb03fe53465101d486095218ab7e`
- 四阶段：validate/warmup/observe/analyze 均 succeeded。

## 监控

由 Agent 每 5 分钟查询同一 task_id 的 metrics/status/get；单次 sleep 均不超过 20 分钟。原始 metrics 保存于 `artifacts/dev-flow/experiments/attempts/0001/metrics.*.json` 与 `artifacts/dev-flow/experiments/baseline/metrics.*.json`。

## 范围与约束

全程仅使用 `dev_sim` 模拟，未实际部署或发布，未要求人工确认。本轮不执行 CD 发布与最终报告，交由后续阶段处理。
