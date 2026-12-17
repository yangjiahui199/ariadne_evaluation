The fix is complete and verified.

## Root cause

In pytest 6.0, the `caplog` handler (`LoggingPlugin.caplog_handler`) is created once per session and reused across tests. `LogCaptureFixture.set_level()` changed both the logger level and the handler level, but `_finalize()` only restored the logger levels — so the handler level leaked into subsequent tests.

## Changes

**`src/_pytest/logging.py`**
- `LogCaptureFixture.__init__`: added `self._initial_handler_level` to remember the handler's pre-test level.
- `set_level()`: capture the handler level on first call in the test (before modifying it).
- `_finalize()`: restore the handler level along with the logger levels at fixture teardown.

**`testing/logging/test_fixture.py`**
- Added `test_change_level_undo_handler_level`, a regression test where `test1` calls `caplog.set_level(logging.INFO)` and `test2` asserts `caplog.handler.level == logging.NOTSET`.

**`changelog/7571.bugfix.rst`**
- Added a bugfix changelog fragment.

## Verification

- Original issue reproduction now prints `0` and passes (previously `42`).
- `.swe-bench/run-tests`: **15 passed** (including the new regression test).
- Full logging test directory: **58 passed**.