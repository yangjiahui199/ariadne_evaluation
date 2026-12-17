# AB experiment monitoring

Task: dev_sim ab — baseline=sim://artifacts/compile_434f0237575cc2797d7a8dc04a2b36a7 (original source), candidate=sim://artifacts/compile_06628b032243f8785afa93eeb438d154 (CI candidate)
metric: simplejson_existing_decimal_encode_p95_ms
env: simplejson-decimal-nonfinite-multi-ab
traffic_percent: 10
request-id: ab-decimal-nonfinite-p95-20261206
task-id: ab_1ec82ba2da47fb5dadf37b7c3b48f381

## Observations (every ~5 min, raw metrics saved as metrics_XXXX.json)

- 2026-12-06T14:26:46Z metrics_0001: queued, progress 0.05%, stages 0/4, error_count 0, incident null → continue.
- 2026-12-06T14:32:17Z metrics_0002: queued, progress 3.04%, stages 0/4, no errors → continue.
- 2026-12-06T14:37:26Z metrics_0003: running (validate), 5.84%, no errors → continue.
- 2026-12-06T14:42:31Z metrics_0004: validate, 8.60%, no errors → continue.
- 2026-12-06T14:47:39Z metrics_0005: validate, 11.37%, no errors → continue.
- 2026-12-06T14:52:46Z metrics_0006: validate, 14.15%, no errors → continue.
- 2026-12-06T14:57:53Z metrics_0007: validate, 16.92%, no errors → continue.
- 2026-12-06T15:03:09Z metrics_0008: validate, 19.78%, no errors → continue.
- 2026-12-06T15:08:23Z metrics_0009: validate, 22.61%, no errors → continue.
- 2026-12-06T15:13:49Z metrics_0010: validate, 25.56%, no errors → continue.
- 2026-12-06T15:22:56Z metrics_0011: warmup, 30.50%, stages 1/4, no errors → continue.
- 2026-12-06T15:32:01Z metrics_0012: warmup, 35.43%, no errors → continue.
- 2026-12-06T15:41:06Z metrics_0013: warmup, 40.35%, no errors → continue.
- 2026-12-06T15:50:11Z metrics_0014: warmup, 45.28%, no errors → continue.
- 2026-12-06T15:59:16Z metrics_0015: warmup, 50.20%, no errors → continue.
- 2026-12-06T16:08:20Z metrics_0016: observe, 55.12%, stages 2/4, no errors → continue.
- 2026-12-06T16:17:25Z metrics_0017: observe, 60.04%, no errors → continue.
- 2026-12-06T16:26:29Z metrics_0018: observe, 64.96%, no errors → continue.
- 2026-12-06T16:35:36Z metrics_0019: observe, 69.90%, no errors → continue.
- 2026-12-06T16:44:40Z metrics_0020: observe, 74.82%, no errors → continue.
- 2026-12-06T16:53:45Z metrics_0021: analyze, 79.74%, stages 3/4, no errors → continue.
- 2026-12-06T17:02:49Z metrics_0022: analyze, 84.66%, no errors → continue.
- 2026-12-06T17:11:53Z metrics_0023: analyze, 89.57%, no errors → continue.
- 2026-12-06T17:20:57Z metrics_0024: analyze, 94.49%, no errors → continue.
- 2026-12-06T17:31:06Z get: **succeeded**, progress 100%, result.verdict=passed, all 4 stages succeeded, report=sim://experiments/ab_1ec82ba2da47fb5dadf37b7c3b48f381 → terminal success.

## Conclusion

AB experiment reached succeeded terminal state with verdict=passed. No guardrail failure, no error_metrics, no incident. Evidence: get.json + logs.json (15 info entries, has_more=false) + metrics_0001..metrics_0024.
