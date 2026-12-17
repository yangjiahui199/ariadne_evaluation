The fix is complete and verified.

## Change

`django/db/models/functions/datetime.py` — `TruncDate.as_sql()` and `TruncTime.as_sql()` were bypassing the `TimezoneMixin.get_tzname()` helper and always using `timezone.get_current_timezone_name()`, discarding any explicit `tzinfo` passed to the constructor. Both now call `self.get_tzname()`, which:

- returns `None` when `settings.USE_TZ` is false (unchanged behavior),
- returns the current timezone name when no `tzinfo` is given (unchanged behavior),
- returns the name of the explicitly supplied `tzinfo` object (the fix), using `timezone._get_timezone_name()` just like `Extract` does.

## Tests

Added two regression tests in `tests/db_functions/datetime/test_extract_trunc.py` (`DateFunctionWithTimeZoneTests`):

- `test_trunc_date_func_with_timezone` — `TruncDate`/`TruncTime` with `tzinfo=Australia/Melbourne` return the date/time in that zone (2015-06-15 23:30 UTC → 2015-06-16 09:30 Melbourne), despite the project timezone being UTC.
- `test_trunc_date_func_explicit_timezone_priority` — explicit `tzinfo=UTC` takes precedence over a `timezone.override(Melbourne)`.

## Verification

- `.swe-bench/run-tests` (`db_functions.datetime.test_extract_trunc`): 81 tests, OK (2 skipped).
- Full `db_functions` suite: 305 tests, OK (12 skipped).

Unrelated behavior (default-timezone handling, `USE_TZ=False` path, DateField/TimeField inputs) is preserved, as confirmed by the existing tests.