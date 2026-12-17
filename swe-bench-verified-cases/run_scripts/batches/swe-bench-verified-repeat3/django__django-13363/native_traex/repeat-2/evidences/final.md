Implemented the fix.

## Change

`django/db/models/functions/datetime.py` — `TruncDate.as_sql()` and `TruncTime.as_sql()` previously called `timezone.get_current_timezone_name()` unconditionally, discarding any `tzinfo` passed to the function. Both now use the inherited `TimezoneMixin.get_tzname()`, which:

- returns `None` when `USE_TZ` is `False`,
- uses the explicitly supplied `tzinfo` when provided,
- falls back to the current timezone otherwise.

```python
class TruncDate(TruncBase):
    def as_sql(self, compiler, connection):
        lhs, lhs_params = compiler.compile(self.lhs)
        tzname = self.get_tzname()
        sql = connection.ops.datetime_cast_date_sql(lhs, tzname)
        return sql, lhs_params
```

and the analogous change in `TruncTime`.

## Verification

- Wrote temporary reproduction tests covering `TruncDate(..., tzinfo=...)`, `TruncTime(..., tzinfo=...)`, and explicit-`tzinfo` precedence over `timezone.override()`: **all 3 failed on the unpatched source and passed after the fix**. The temporary file was removed afterward.
- `.swe-bench/run-tests` (`db_functions.datetime.test_extract_trunc`): 79 tests passed, 2 skipped.
- Full `db_functions` package: 303 passed, 12 skipped.
- `timezones` + `aggregation` suites: 163 passed, 8 skipped.

Only the source file is modified; no unrelated behavior changes.