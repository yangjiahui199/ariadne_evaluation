# Baseline compile monitoring (AB baseline build)

Task: dev_sim compile — repo=simplejson/simplejson, ref=36644c533f62ac9ba8a59c613fa49a29243c0b994d3ebafe9bddbb58c2375842 (original source baseline snapshot)
request-id: ab-baseline-decimal-nonfinite-compile-20261206
task-id: compile_434f0237575cc2797d7a8dc04a2b36a7

## Observations (every ~5 min)

- 2026-12-06T13:42:43Z metrics_0001: queued, progress 0.46%, stages 0/4, error_count 0, incident null → continue.
- 2026-12-06T13:43:19Z metrics_0002: queued, progress 1.85%, stages 0/4, error_count 0, incident null → continue.
- 2026-12-06T13:48:34Z metrics_0002(running): checkout, 13.90%, no errors → continue.
- 2026-12-06T13:53:40Z metrics_0003: checkout, 25.58%, no errors → continue.
- 2026-12-06T13:58:52Z metrics_0004: dependencies, 37.52%, stages 1/4, no errors → continue.
- 2026-12-06T14:04:02Z metrics_0005: dependencies, 49.37%, no errors → continue.
- 2026-12-06T14:09:08Z metrics_0006: compile, 61.04%, stages 2/4, no errors → continue.
- 2026-12-06T14:14:13Z metrics_0007: compile, 72.69%, no errors → continue.
- 2026-12-06T14:19:18Z metrics_0008: package, 84.34%, stages 3/4, no errors → continue.
- 2026-12-06T14:24:23Z metrics_0009: package, 95.99%, no errors → continue.
- 2026-12-06T14:26:07Z get: **succeeded**, progress 100%, artifact=sim://artifacts/compile_434f0237575cc2797d7a8dc04a2b36a7 → terminal success (baseline artifact).
