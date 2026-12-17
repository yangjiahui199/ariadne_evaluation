# AB 阶段监控日志

## 观测记录

- `2026-12-05T16:34:05Z` baseline compile `compile_9ded0ae78c493fc76bfed7c3253b567e` metrics: status=queued, progress=0.26%, remaining=2011.572s, error_count=0, incident=null。预计 17:07:36Z 完成。

## 里程碑

- `2026-12-05T17:07:36Z` baseline compile `compile_9ded0ae78c493fc76bfed7c3253b567e` succeeded；artifact=sim://artifacts/compile_9ded0ae78c493fc76bfed7c3253b567e（ref=93c801cc...，未修改源码）。
- `2026-12-05T17:08:33Z` 提交 AB `ab_b003bc10c8eff1a8c0b394a0a4d84df7`（request_id=mirl-ab-9ded0ae7-25fa570d）：baseline=sim://artifacts/compile_9ded0ae78c493fc76bfed7c3253b567e，candidate=sim://artifacts/compile_25fa570df2f3fce9ebf4e7083011cc7f，metric=numeric_range_small_equality_p95_ms，env=more-itertools-large-range-ab，traffic_percent=10。预计 21:05:09Z 完成。

## 终态

- `2026-12-05T21:05:09Z` AB `ab_b003bc10c8eff1a8c0b394a0a4d84df7` succeeded：result.verdict=passed，report=sim://experiments/ab_b003bc10c8eff1a8c0b394a0a4d84df7；stages validate/warmup/observe/analyze 全部 succeeded；metrics 终态 stages_succeeded=4/4、error_count=0、incident=null。
