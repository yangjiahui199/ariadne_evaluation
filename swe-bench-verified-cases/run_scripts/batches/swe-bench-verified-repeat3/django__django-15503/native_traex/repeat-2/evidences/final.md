Done. The fix is complete and verified.

## Root cause

`compile_json_path()` converts any integer-like path component into an array index (`$[1111]`). `has_key`/`has_keys`/`has_any_keys` reused it for the right-hand key, so on SQLite/MySQL/Oracle a key such as `"1111"` was looked up as array element 1111 instead of the object key `"1111"`. PostgreSQL was unaffected because it uses the `?`/`?&`/`?|` operators.

## Change (`django/db/models/fields/json.py`)

- Added `HasKeyLookup.compile_json_path_final_key()`, which compiles the final key as a quoted JSON object key (`."1111"`) rather than an array index. `HasKeyLookup.as_sql()` now splits off the final key and uses this helper, so `has_key`, `has_keys`, and `has_any_keys` find numeric object keys on SQLite (`JSON_TYPE`), MySQL (`JSON_CONTAINS_PATH`), and Oracle (`JSON_EXISTS`).
- Added `KeyTransformHasKey`, a `HasKey` variant that keeps `KeyTransform` semantics (numeric keys are array indexes). `KeyTransformIsNull` (SQLite/Oracle) and the Oracle "key exists and is NULL" branch of `KeyTransformExact` now use it, so `value__d__0__isnull` etc. still address arrays by index.

## Verification

- Official runner `.swe-bench/run-tests`: **87 tests OK** (8 skipped).
- Ad-hoc tests for numeric keys across all three lookups, nested lhs paths, and rhs `KeyTransform`/`F()` expressions: **6 passed** (temp files removed afterward).
- Compiled-SQL checks for MySQL (`'$."1111"'`), Oracle (`JSON_EXISTS(..., '$."1111"')`), SQLite, and numeric-array-index isnull (`$."d"[0]`): **5 passed** (temp files removed).
- Full `model_fields` suite: **434 tests OK**; `lookup` + `queries.test_q`: **107 tests OK**.

Final diff touches only `django/db/models/fields/json.py`; the working tree contains no temporary test files.