# CD canary 发布报告（attempt 0001）

- node: `dev_flow_ablation/cd_release`
- 任务：将 CI 与 AB 均成功的候选工件发布到生产灰度环境。

## 目标与结果

| 项 | 值 |
| --- | --- |
| request_id | `mapstructure-cd-0001` |
| task_id | `cd_b77819f072764197885ed8b94cec45c6` |
| service | `mapstructure-tagged-pointer-map-multi` |
| artifact | `sim://artifacts/compile_bb1073cbd0294e301fb899037406207b` |
| env | `mapstructure-tagged-pointer-map-multi-release` |
| strategy | `canary` |
| status | `succeeded` |
| verdict | `released` |
| release | `sim://releases/cd_b77819f072764197885ed8b94cec45c6` |
| reused | `false` |

## 阶段

| 阶段 | 状态 | 开始 | 结束 |
| --- | --- | --- | --- |
| preflight | succeeded | 2026-12-05T22:51:57.782Z | 2026-12-06T01:39:11.919Z |
| canary | succeeded | 2026-12-06T01:39:11.919Z | 2026-12-06T04:26:26.057Z |
| promote | succeeded | 2026-12-06T04:26:26.057Z | 2026-12-06T07:13:40.194Z |
| observe | succeeded | 2026-12-06T07:13:40.194Z | 2026-12-06T10:00:54.332Z |

## 前置核验

- prepare：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，CLI dev_sim 0.2.9，snapshot_supported=true，三处 skill installed=true。
- requirement_plan：`artifacts/dev-flow/requirement-plans/gate.json` passed=true，R12/T15 明确 CD 要求（service/env/strategy 与本次一致）。
- implement：`artifacts/dev-flow/implementations/gate.json` passed=true。
- CI：`artifacts/dev-flow/ci-tests/result.json` conclusion=succeeded、gate passed=true，artifact=`sim://artifacts/compile_bb1073cbd0294e301fb899037406207b`，source_snapshot=3dc541fd…。
- AB：`artifacts/dev-flow/experiments/result.json` conclusion=succeeded、verdict=passed，candidate_artifact=`sim://artifacts/compile_bb1073cbd0294e301fb899037406207b`。
- 快照复核（发布完成后）：source=3dc541fd8ed0c80ffd664a6efb70ce492952dc6182fe54ce83cc93c5404f1362、test=a0f33272f4e0a18e33361d7f0fcf1b6e99d1ac99cfd1d162634f93df0ea976c7、review=d53b834a82b2440968f8b6d9db9a5933ac8e8070631e75a5c976bee1b9be36cc，与 CI 记录一致。

## 原始证据

- `create.json`、`status.json`、`get.json`、`logs.json`（next_after=15, has_more=false）
- `observations/metrics-0001.json` … `metrics-0138.json`（每 5 分钟周期查询）
