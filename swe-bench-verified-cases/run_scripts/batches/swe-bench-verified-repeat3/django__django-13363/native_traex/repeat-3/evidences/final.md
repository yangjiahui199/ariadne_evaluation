Done. The fix is in `django/db/models/functions/datetime.py`:

## Change

`TruncDate.as_sql()` and `TruncTime.as_sql()` previously ignored any explicitly passed `tzinfo` by calling `timezone.get_current_timezone_name()` unconditionally. They now use `self.get_tzname()` inherited from `TimezoneMixin`, which:

- returns the name of the explicitly passed `tzinfo` when provided (via `timezone._get_timezone_name`),
- falls back to `get_current_timezone_name()` when `tzinfo` is `None`,
- returns `None` when `settings.USE_TZ` is `False` (same as before).

```diff
@@ -292,7 +292,7 @@ class TruncDate(TruncBase):
-        tzname = timezone.get_current_timezone_name() if settings.USE_TZ else None
+        tzname = self.get_tzname()
@@ -305,7 +305,7 @@ class TruncTime(TruncBase):
-        tzname = timezone.get_current_timezone_name() if settings.USE_TZ else None
+        tzname = self.get_tzname()
```

## Verification

- Wrote a temporary test reproducing the report: with `TIME_ZONE='UTC'`, a datetime of `2015-06-15 23:30 UTC` should yield `2015-06-16` for `TruncDate(..., tzinfo=Australia/Melbourne)` and `09:30` for `TruncTime(...)`. It failed before the fix (`2015-06-15 != 2015-06-16`) and passed after, including explicit-tzinfo-over-active-timezone priority and fixed-offset `datetime.timezone` objects. The temporary test file was then removed.
- `db_functions.datetime.test_extract_trunc`: 79 tests pass (2 skipped).
- Full `db_functions` package: 303 tests pass (12 skipped).
- Only `django/db/models/functions/datetime.py` is modified; no test files or unrelated behavior changed.