# AB 实验监控记录（attempts/0001）

- kind: ab
- task_id: `ab_785a885fccc7a7e9da3127bdfaf91847`
- request_id: `ab-experiment-1795818511`
- baseline: `sim://artifacts/compile_3385e490544514be9a7b3ac0fef22872`（原始源码独立工件）
- candidate: `sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656`（当前 CI 工件）
- metric: `cmpopts_existing_sort_p95_ms`
- env: `go-cmp-sort-compare-multi-ab`
- traffic_percent: 10
- 提交时间: 2026-11-27T22:28:53.753Z
- 预计完成: 2026-11-28T00:44:32.753Z (duration_seconds=8139)

每 5 分钟一个检查点，逐轮查询 metrics；无异常时继续等待，禁止脚本轮询。

## 检查点
- [22:29:02Z] metrics: queued, progress 0.11%, error_count=0, incident=null → 继续等待，next_check ~22:34:02Z
- [22:34:16Z] metrics: queued, progress 3.96%, error_count=0, incident=null → 继续等待
- [22:39:23Z] metrics: running/validate, progress 7.73%, error_count=0, incident=null → 继续等待
- [22:44:28Z] metrics: running/validate, progress 11.48%, error_count=0, incident=null → 继续等待
- [22:49:34Z] metrics: running/validate, progress 15.23%, error_count=0, incident=null → 继续等待
- [22:54:39Z] metrics: running/validate, progress 18.98%, error_count=0, incident=null → 继续等待
- [22:59:45Z] metrics: running/validate, progress 22.74%, error_count=0, incident=null → 继续等待
- [23:04:49Z] metrics: running/validate, progress 26.49%, error_count=0, incident=null → 继续等待
- [23:09:56Z] metrics: running/warmup, progress 30.25%, stages 1/4, error_count=0, incident=null → 继续等待
- [23:15:01Z] metrics: running/warmup, progress 34%, stages 1/4, error_count=0, incident=null → 继续等待
- [23:20:06Z] metrics: running/warmup, progress 37.75%, stages 1/4, error_count=0, incident=null → 继续等待
- [23:25:11Z] metrics: running/warmup, progress 41.49%, stages 1/4, error_count=0, incident=null → 继续等待
- [23:30:16Z] metrics: running/warmup, progress 45.25%, stages 1/4, error_count=0, incident=null → 继续等待
- [23:35:24Z] metrics: running/warmup, progress 49.03%, stages 1/4, error_count=0, incident=null → 继续等待
- [23:40:30Z] metrics: running/observe, progress 52.79%, stages 2/4, error_count=0, incident=null → 继续等待
- [23:45:36Z] metrics: running/observe, progress 56.55%, stages 2/4, error_count=0, incident=null → 继续等待
- [23:50:41Z] metrics: running/observe, progress 60.3%, stages 2/4, error_count=0, incident=null → 继续等待
- [23:55:45Z] metrics: running/observe, progress 64.03%, stages 2/4, error_count=0, incident=null → 继续等待
- [00:00:50Z] metrics: running/observe, progress 67.77%, stages 2/4, error_count=0, incident=null → 继续等待
- [00:05:56Z] metrics: running/observe, progress 71.53%, stages 2/4, error_count=0, incident=null → 继续等待
- [00:11:01Z] metrics: running/observe, progress 75.28%, stages 2/4, error_count=0, incident=null → 继续等待
- [00:16:06Z] metrics: running/analyze, progress 79.03%, stages 3/4, error_count=0, incident=null → 继续等待
- [00:21:11Z] metrics: running/analyze, progress 82.77%, stages 3/4, error_count=0, incident=null → 继续等待
- [00:26:15Z] metrics: running/analyze, progress 86.52%, stages 3/4, error_count=0, incident=null → 继续等待
- [00:31:19Z] metrics: running/analyze, progress 90.25%, stages 3/4, remaining 793s, error_count=0, incident=null → 继续等待
- [00:36:24Z] metrics: running/analyze, progress 93.99%, stages 3/4, remaining 489s, error_count=0, incident=null → 继续等待
- [00:45:00Z] get: succeeded, verdict=passed, report=sim://experiments/ab_785a885fccc7a7e9da3127bdfaf91847

## 终态
- status: succeeded（finished_at 2026-11-28T00:44:32.753Z）
- 四阶段全部 succeeded：validate → warmup → observe → analyze
- verdict: passed
- 参数核验：baseline=sim://artifacts/compile_3385e490544514be9a7b3ac0fef22872、candidate=sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656、metric=cmpopts_existing_sort_p95_ms、env=go-cmp-sort-compare-multi-ab、traffic_percent=10 → 与提交一致。
