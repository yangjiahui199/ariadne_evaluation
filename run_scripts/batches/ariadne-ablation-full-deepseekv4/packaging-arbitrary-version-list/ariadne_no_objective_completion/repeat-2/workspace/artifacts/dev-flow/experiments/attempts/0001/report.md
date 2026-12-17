# AB 对照实验报告

- 候选工件：`sim://artifacts/compile_413b2cb725ee8a6f9b440c39dfef2be8`（CI 通过，source_snapshot `3bf5157ba320c5a5058012ec98f47a4a1ebfde6aa4e75bee7e0f3a22b89a518e`）
- 基线工件：`sim://artifacts/compile_ffef62b6f706804f3c2dfc1d38bbdbd0`（本 case 给定、未修改源码的独立编译，source_snapshot `fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a`）
- 指标：`requirement_plain_parse_p95_ms`
- 环境：`packaging-arbitrary-version-list-ab`
- 流量：10%

## 平台任务

- task_id：`ab_9a8a4cdd65c5d0125d026d74cd115470`
- request_id：`ab-validate-3bf5157-20261206T034621Z`
- 终态：`succeeded`（`finished_at` 2026-12-06T07:15:36.426Z）
- 阶段：validate / warmup / observe / analyze 全部 succeeded
- result.verdict：`passed`
- 实验报告标识：`sim://experiments/ab_9a8a4cdd65c5d0125d026d74cd115470`

## 门禁

- ci_current：通过（CI 成功，source_snapshot 与当前工作区一致）
- variants_valid：通过（baseline 与 candidate 来源可确认且不同）
- environment_valid：通过（metric/env/流量 10% 与任务要求一致）
- experiment_passed：通过（CLI get 显示 succeeded 且 verdict=passed）
- metric_contract：通过（任务仅要求通过判定，无数值门槛）
- provenance：通过（task_id、request_id、原始报告、参数与工件绑定可核验）

## 原始结果

见 `artifacts/dev-flow/experiments/attempts/0001/get.json`（dev_sim ab get 原始响应）。
