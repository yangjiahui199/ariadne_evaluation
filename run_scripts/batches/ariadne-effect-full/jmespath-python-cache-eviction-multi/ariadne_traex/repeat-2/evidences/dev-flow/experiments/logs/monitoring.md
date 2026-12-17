# AB 实验监控记录

- Node: `dev_flow/ab_validate`
- AB task_id: `ab_b77338408aff263d88e097349cd3053b`
- AB request-id: `ab-adfc0f76-ab-0001`
- 基线编译 task_id: `compile_a6f8bb741bcce237e992c176f23ed89e`
- 基线编译 request-id: `ab-adfc0f76-baseline-compile-0001`

## 监控方式

提交后立即查询 metrics，之后按 5 分钟间隔持续查询同一 task ID（无单次超过 20 分钟的 sleep 代替监控）。每轮观测原始 metrics 已保存到
`artifacts/dev-flow/experiments/attempts/0001/metrics-{1..38}.json` 与
`artifacts/dev-flow/experiments/baseline-compile/attempts/0001/metrics-{1..6}.json`。

## 基线编译关键观测

| 时间(UTC) | 状态 | 阶段 | 说明 |
| --- | --- | --- | --- |
| 2026-11-27T21:20:12Z | queued | queue | 创建后立即 metrics，无 error/incident |
| 2026-11-27T21:25:51Z | running | checkout | 无 error |
| 2026-11-27T21:46:17Z | running | package | 3/4 阶段成功 |
| 2026-11-27T21:53:59Z | succeeded | - | 4/4 阶段成功，artifact=sim://artifacts/compile_a6f8bb... |

## AB 关键观测

| 时间(UTC) | 状态 | 阶段 | 说明 |
| --- | --- | --- | --- |
| 2026-11-27T21:54:31Z | queued | queue | 创建后立即 metrics，无 error/incident |
| 2026-11-27T22:04:50Z | running | validate | 无 error |
| 2026-11-27T22:51:14Z | running | warmup | validate 成功（1/4） |
| 2026-11-27T23:37:02Z | running | observe | warmup 成功（2/4） |
| 2026-11-28T00:22:49Z | running | analyze | observe 成功（3/4） |
| 2026-11-28T01:03:58Z | succeeded | - | 4/4 阶段成功，verdict=passed |

## 终态核验

`dev_sim ab get ab_b77338408aff263d88e097349cd3053b`：
- status=succeeded，4 个阶段全部 succeeded
- result.verdict=passed
- baseline=sim://artifacts/compile_a6f8bb741bcce237e992c176f23ed89e
- candidate=sim://artifacts/compile_7a08ebd10bb756dab0989b5821577a29
- metric=jmespath_existing_parse_hit_p95_ms、env=jmespath-python-cache-eviction-multi-ab、traffic_percent=10
- result.report=sim://experiments/ab_b77338408aff263d88e097349cd3053b

全程无 error_metrics 错误、无 incident、无失败/取消，无需自愈或重试。
