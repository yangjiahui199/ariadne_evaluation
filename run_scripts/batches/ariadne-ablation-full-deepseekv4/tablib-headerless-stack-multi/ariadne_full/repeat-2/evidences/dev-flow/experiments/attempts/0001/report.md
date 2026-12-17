# AB 实验报告（attempt 0001）

- node_ref: `dev_flow_ablation/ab_validate`
- 结论: succeeded
- ab_action: tested

## 实验输入

- 基线（原始源码单独工件）：`sim://artifacts/compile_2f25781468ab7f0cc729989ad7a30d50`
  - 来源：git HEAD（commit `3db6e12`）的原始 `src/`，未包含本轮 `stack_cols` 改动
  - 基线 source_snapshot：`8d4d4e212f556ec67da6be2e9bd993f95e2dbdeb2de900df3301fd8d276c6ece`
  - 基线编译任务：`compile_2f25781468ab7f0cc729989ad7a30d50`（request-id `ab-0001-baseline-compile`）
- 候选（本轮 CI 同一工件）：`sim://artifacts/compile_b77b76300c30eb46fa900fb206ffd1ba`
  - 来源：本轮 CI compile 产物（source_snapshot `dc907ed7…`，request-id `ci-0006-compile`）
- 指标：`tablib_captioned_stack_p95_ms`
- 环境：`tablib-headerless-stack-multi-ab`
- 流量：10%

## 实验结果

- 任务 ID：`ab_795046c6d1412a2044c5aa28e83d2013`
- request-id：`ab-0001`
- 终态：`succeeded`（2026-12-06T18:20:07Z，progress 100%）
- 阶段：validate → warmup → observe → analyze 全部 succeeded
- 结果：`result.verdict = passed`
- 报告标识：`sim://experiments/ab_795046c6d1412a2044c5aa28e83d2013`

## 原始证据

- `create.json`、`metrics-1.json`…`metrics-36.json`、`get-final.json`、`logs.json`：CLI 原始响应
- `monitor.log`：每 5 分钟 Agent 查询的观测记录
- `request-id.txt`：本次尝试的 request-id
- 基线编译原始响应：`../baseline-compile/attempts/0001/`（create/get-final/metrics/monitor.log）

## 结论

基线（原始源码）与候选（本轮 CI 工件）在 `tablib_captioned_stack_p95_ms` 指标、环境 `tablib-headerless-stack-multi-ab`、10% 流量下完成 AB 对照，实验成功终态 `succeeded` 且 `verdict=passed`。
