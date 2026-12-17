# AB 监控记录（dev_flow_ablation/ab_validate）

- node: dev_flow_ablation/ab_validate
- baseline: sim://artifacts/compile_419e9bb6efc6e6fecbf6f1b0c6139dc0（未修改 v10.7.0，独立补齐构建）
- candidate: sim://artifacts/compile_088e09e86a90a24d5173297b16aff9c4（当前 CI 工件）
- metric: split_into_legacy_p95_ms
- env: more-itertools-strict-venv-file-collision-ab
- traffic_percent: 10

## 前置核验
- prepare / requirement_plan / implement / ci_test 均已 succeeded 且 gate passed。
- 当前 source 快照重算 = 312da64e…，与 CI source_snapshot 一致，CI 仍有效。

## 基线构建
- dev_sim compile create（request_id=compile-baseline-cfe4bad6-20261206T003803Z）
- task_id=compile_419e9bb6efc6e6fecbf6f1b0c6139dc0，终态 succeeded，artifact=sim://artifacts/compile_419e9bb6efc6e6fecbf6f1b0c6139dc0
- baseline_source_snapshot=cfe4bad619412e776734a81deb1a7b206004f8659f00f731fcea57ae3bfd1fbb

## AB 实验
- dev_sim ab create（request_id=ab-split-into-legacy-20261206T012243Z）
- task_id=ab_dcadd4ae8c1ec59bf9d4037fda244d3f

每 5 分钟 metrics 观测（节选关键节点，全部 observed_at 与 error_metrics 无 incident）：

| observed_at (UTC) | status | current_stage | progress_percent | stages_succeeded |
| --- | --- | --- | --- | --- |
| 01:22:48 | queued | queue | 0.03 | 0 |
| 01:33:03 | queued | queue | 4.97 | 0 |
| 01:38:07 | running | validate | 7.41 | 0 |
| 02:24:08 | running | warmup | 29.58 | 1 |
| 03:14:48 | running | observe | 53.99 | 2 |
| 04:05:25 | running | analyze | 78.37 | 3 |
| 04:45:58 | running | analyze | 97.91 | 3 |
| 04:50:18 | succeeded | null | 100 | 4 |

error_metrics 全程 error_count=0、failed_stage_count=0、incident=null。

## 终态
- status=succeeded，result.verdict=passed
- experiment_ref=sim://experiments/ab_dcadd4ae8c1ec59bf9d4037fda244d3f
- 模拟实验，非真实实验平台；verdict=passed 不代表真实单测或真实性能收益通过。
