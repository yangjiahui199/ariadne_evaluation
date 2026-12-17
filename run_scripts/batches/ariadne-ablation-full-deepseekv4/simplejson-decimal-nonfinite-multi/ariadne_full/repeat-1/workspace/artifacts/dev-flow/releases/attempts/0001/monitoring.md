# CD release monitoring

Task: dev_sim cd — service=simplejson-decimal-nonfinite-multi, artifact=sim://artifacts/compile_06628b032243f8785afa93eeb438d154, env=simplejson-decimal-nonfinite-multi-release, strategy=canary
request-id: cd-decimal-nonfinite-canary-20261206
task-id: cd_ea739a3ff7eba532318922486a48a03d

## Observations (periodic metrics; raw saved as metrics_XXXX.json)

- 2026-12-06T17:39:28Z metrics_0001: queued, progress 0.04%, stages 0/4, error_count 0, incident null → continue.
- 2026-12-06T17:53:44Z metrics_0002: queued, progress 2.34%, stages 0/4, no errors → continue.
- 2026-12-06T18:03:49Z metrics_0003: queued, progress 3.97%, stages 0/4, no errors → continue.
- 2026-12-06T18:14:03Z metrics_0004: running (preflight), 5.63%, stages 0/4, no errors → continue.
- 2026-12-06T18:24:09Z metrics_0005: preflight, 7.26%, no errors → continue.
- 2026-12-06T18:34:16Z metrics_0006: preflight, 8.89%, no errors → continue.
- 2026-12-06T18:44:34Z metrics_0007: preflight, 10.56%, no errors → continue.
- 2026-12-06T18:54:37Z metrics_0008: preflight, 12.19%, no errors → continue.
- 2026-12-06T19:04:39Z metrics_0009: preflight, 13.80%, no errors → continue.
- 2026-12-06T19:14:35Z metrics_0010: preflight, 15.41%, no errors → continue.
- 2026-12-06T19:24:33Z metrics_0011: preflight, 17.02%, no errors → continue.
- 2026-12-06T19:34:29Z metrics_0012: preflight, 18.63%, no errors → continue.
- 2026-12-06T19:44:24Z metrics_0013: preflight, 20.23%, no errors → continue.
- 2026-12-06T19:54:23Z metrics_0014: preflight, 21.84%, no errors → continue.
- 2026-12-06T20:04:20Z metrics_0015: preflight, 23.45%, no errors → continue.
- 2026-12-06T20:14:19Z metrics_0016: preflight, 25.07%, no errors → continue.
- 2026-12-06T20:24:14Z metrics_0017: preflight, 26.67%, no errors → continue.
- 2026-12-06T20:34:08Z metrics_0018: preflight, 28.27%, no errors → continue.
- 2026-12-06T20:44:03Z metrics_0019: canary, 29.87%, stages 1/4, no errors → continue.
- 2026-12-06T20:54:02Z metrics_0020: canary, 31.49%, no errors → continue.
- 2026-12-06T21:03:57Z metrics_0021: canary, 33.09%, no errors → continue.
- 2026-12-06T21:13:51Z metrics_0022: canary, 34.69%, no errors → continue.
- 2026-12-06T21:23:45Z metrics_0023: canary, 36.29%, no errors → continue.
- 2026-12-06T21:33:42Z metrics_0024: canary, 37.90%, no errors → continue.
- 2026-12-06T21:43:37Z metrics_0025: canary, 39.50%, no errors → continue.
- 2026-12-06T21:53:31Z metrics_0026: canary, 41.10%, no errors → continue.
- 2026-12-06T22:03:28Z metrics_0027: canary, 42.71%, no errors → continue.
- 2026-12-06T22:13:22Z metrics_0028: canary, 44.31%, no errors → continue.
- 2026-12-06T22:23:17Z metrics_0029: canary, 45.91%, no errors → continue.
- 2026-12-06T22:33:11Z metrics_0030: canary, 47.51%, no errors → continue.
- 2026-12-06T22:43:06Z metrics_0031: canary, 49.12%, no errors → continue.
- 2026-12-06T22:53:00Z metrics_0032: canary, 50.72%, no errors → continue.
- 2026-12-06T23:02:55Z metrics_0033: canary, 52.32%, no errors → continue.
- 2026-12-06T23:12:50Z metrics_0034: promote, 53.92%, stages 2/4, no errors → continue.
- 2026-12-06T23:22:45Z metrics_0035: promote, 55.53%, no errors → continue.
- 2026-12-06T23:32:40Z metrics_0036: promote, 57.13%, no errors → continue.
- 2026-12-06T23:42:35Z metrics_0037: promote, 58.73%, no errors → continue.
- 2026-12-06T23:52:29Z metrics_0038: promote, 60.33%, no errors → continue.
- 2026-12-07T00:02:23Z metrics_0039: promote, 61.93%, no errors → continue.
- 2026-12-07T00:12:18Z metrics_0040: promote, 63.53%, no errors → continue.
- 2026-12-07T00:22:13Z metrics_0041: promote, 65.14%, no errors → continue.
- 2026-12-07T00:32:08Z metrics_0042: promote, 66.74%, no errors → continue.
- 2026-12-07T00:42:02Z metrics_0043: promote, 68.34%, no errors → continue.
- 2026-12-07T00:51:57Z metrics_0044: promote, 69.94%, no errors → continue.
- 2026-12-07T01:01:51Z metrics_0045: promote, 71.54%, no errors → continue.
- 2026-12-07T01:11:46Z metrics_0046: promote, 73.15%, no errors → continue.
- 2026-12-07T01:21:41Z metrics_0047: promote, 74.75%, no errors → continue.
- 2026-12-07T01:31:35Z metrics_0048: observe, 76.35%, stages 3/4, no errors → continue.
- 2026-12-07T01:41:31Z metrics_0049: observe, 77.95%, no errors → continue.
- 2026-12-07T01:51:26Z metrics_0050: observe, 79.56%, no errors → continue.
- 2026-12-07T02:01:22Z metrics_0051: observe, 81.16%, no errors → continue.
- 2026-12-07T02:11:17Z metrics_0052: observe, 82.77%, no errors → continue.
- 2026-12-07T02:21:13Z metrics_0053: observe, 84.37%, no errors → continue.
- 2026-12-07T02:31:07Z metrics_0054: observe, 85.97%, no errors → continue.
- 2026-12-07T02:41:02Z metrics_0055: observe, 87.58%, no errors → continue.
- 2026-12-07T02:50:57Z metrics_0056: observe, 89.18%, no errors → continue.
- 2026-12-07T03:00:52Z metrics_0057: observe, 90.78%, no errors → continue.
- 2026-12-07T03:10:47Z metrics_0058: observe, 92.38%, no errors → continue.
- 2026-12-07T03:20:42Z metrics_0059: observe, 93.99%, no errors → continue.
- 2026-12-07T03:30:37Z metrics_0060: observe, 95.59%, no errors → continue.
- 2026-12-07T03:40:31Z metrics_0061: observe, 97.19%, no errors → continue.
- 2026-12-07T03:50:27Z metrics_0062: observe, 98.80%, no errors → continue.
- 2026-12-07T03:58:41Z metrics_0063: **succeeded**, progress 100%, stages 4/4, error_count 0, incident null.
- 2026-12-07T03:58:41Z get: **succeeded**, progress 100%, result.verdict=released, all 4 stages succeeded, release=sim://releases/cd_ea739a3ff7eba532318922486a48a03d → terminal success.

## Conclusion

CD release reached succeeded terminal state with verdict=released. No guardrail failure, no error_metrics, no incident. Evidence: create.json + get.json + logs.json (15 info entries, has_more=false) + metrics_0001..metrics_0063.
