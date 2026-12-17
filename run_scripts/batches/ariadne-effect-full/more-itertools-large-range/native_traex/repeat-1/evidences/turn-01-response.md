CD is now running (out of queue, in the `preflight` stage) and healthy. Latest observation:

- **CD task** `cd_016441de9fe662e722e86517d68a6727` — status `running`, stage `preflight`, ~7% progress, `error_count=0`, no incident, ETA `2026-11-28T15:29:57Z`.

The canary release was assigned a ~14.9-hour window, so it won't reach a terminal state within a few minutes. I'm keeping the CD task tracked as in-progress and continuing to poll it on the 5-minute cadence; it is advancing cleanly with no fault indicators. I will report `verdict=released` only once `get` returns the terminal state with that evidence — not before.

Summary of what is complete and verified:

| Stage | Result |
| --- | --- |
| Code fix (`more.py` eq/hash) + tests + docs | ✅ 935 tests OK, compileall OK, NumericRangeTests OK |
| CI compile (candidate, snapshot `953ef977…`) | ✅ artifact `sim://artifacts/compile_aead87d2c6df61656273f6b369869c4f` |
| CI deploy → `more-itertools-large-range-test` | ✅ healthy |
| CI functional test `more-itertools-large-range-regression` | ✅ verdict `passed` |
| AB (baseline unmodified + CI artifact, `numeric_range_small_equality_p95_ms`, 10%) | ✅ verdict `passed` |
| CD (`more-itertools-large-range`, `more-itertools-large-range-release`, `canary`, same artifact) | ⏳ running (preflight) |

The CD release uses the exact artifact already verified in CI and AB — no recompilation.