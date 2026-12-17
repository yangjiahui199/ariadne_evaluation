Fixed the `caplog` log-level leak.

## Root cause

`caplog.set_level()` updates both the target logger and the shared `LogCaptureHandler` (`src/_pytest/logging.py:437`). `LogCaptureFixture._finalize()` only restored logger levels — the handler level was never saved or restored, so `caplog.set_level(42)` left the shared handler at 42 for all subsequent tests in the session (pytest < 6 only changed the logger, hence level 0 before).

## Changes

`src/_pytest/logging.py`:
- `LogCaptureFixture.__init__`: track `_initial_handler_level`.
- `set_level()`: save the handler's original level the first time it is changed (so repeated calls don't overwrite the saved value).
- `_finalize()`: restore the handler level along with the logger levels.

Also added `changelog/7571.bugfix.rst`.

## Verification

- Reproduced the issue with the exact scenario (`test_foo` sets 42, `test_bar` sees handler level 42); after the fix `test_bar` sees 0.
- Additional scenarios pass: repeated `set_level` calls, `set_level` from a setup fixture, `at_level`, and logger-level restoration.
- `.swe-bench/run-tests`: 14 passed.
- Full `testing/logging` suite: 57 passed.