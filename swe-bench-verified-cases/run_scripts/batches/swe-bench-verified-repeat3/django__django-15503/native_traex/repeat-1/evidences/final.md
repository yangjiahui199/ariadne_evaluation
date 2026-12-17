Implemented and verified the fix. Final workspace contains only the source change in `django/db/models/fields/json.py`.

## What changed

**Root cause:** `HasKeyLookup` built the RHS JSON path with `compile_json_path()`, which converts any int-castable key (e.g. `"1111"`) into an array index (`$[1111]`). SQLite/MySQL/Oracle therefore looked for array element 1111 instead of object key `"1111"`.

**Fix (`django/db/models/fields/json.py`):**
- Added `HasKeyLookup.compile_json_path_final_key()` which always compiles the final RHS key as an object key (`$."1111"`), matching PostgreSQL's `?` operator semantics.
- `HasKeyLookup.as_sql()` now splits the final key from the rest of the path: preceding transforms still use normal path compilation (so `KeyTransform` array indexes like `[1]` are preserved), while the final key uses the new object-key compiler. This applies to `has_key`, `has_keys`, and `has_any_keys` on SQLite/MySQL/Oracle.
- `as_oracle()` forwards extra kwargs so internal callers can override final-key compilation.
- Added `compile_json_path_final_key_as_index()` and used it in the internal `HasKey` uses inside `KeyTransformIsNull.as_oracle/as_sqlite` and `KeyTransformExact.as_oracle`. These reuse `HasKey` to check path existence, where numeric keys must remain array indexes (e.g. `value__d__1__isnull`), preserving existing behavior.

## Verification

- `.swe-bench/run-tests`: **87 tests OK** (skipped 8).
- Full `model_fields` package: **428 tests OK** (skipped 9).
- Temporary regression tests (removed afterward) confirmed on SQLite:
  - `has_key="1234"`, `has_key=1234`, `has_keys=["1234"]`, `has_keys=[1234]`, `has_any_keys=["1234", "5678"]`, and nested `value__nested__has_key="1234"` all fail on base and pass with the fix.
  - Array-index `isnull` lookups still work (`value__d__0__isnull`, `value__d__1__isnull`).
- Generated SQL confirms the intended paths: `$."1111"` for key lookups, `$."d"[1]` for numeric key transforms.