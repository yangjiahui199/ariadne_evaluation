The fix is complete and verified.

## Root cause

In pytest 6.0, `LoggingPlugin` creates a single session-scoped `caplog_handler` shared by all tests. `LogCaptureFixture.set_level()` calls `self.handler.setLevel(level)` but `_finalize()` only restored the *logger* levels, not the handler level. So a level set in one test leaked into the next test's `caplog.handler.level` (and into log capture filtering).

## Fix (`src/_pytest/logging.py`)

- Added `_initial_handler_level` to `LogCaptureFixture`, captured once (on the first `set_level()` call) before the handler level is changed.
- `_finalize()` now restores the handler level in addition to the logger levels, so the documented "log levels set are restored automatically at the end of the test" holds for both the logger and the handler.

## Verification

- Exact issue reproduction: before the fix, `test_bar` fails with `assert 42 == 0`; after the fix it passes, and `caplog.handler.level` is `0` again.
- `caplog.at_level` nesting still restores correctly.
- Full local suite via `.swe-bench/run-tests` and the whole `testing/logging/` directory: **57 passed**.
- The change is left in the working tree (only `src/_pytest/logging.py` modified).