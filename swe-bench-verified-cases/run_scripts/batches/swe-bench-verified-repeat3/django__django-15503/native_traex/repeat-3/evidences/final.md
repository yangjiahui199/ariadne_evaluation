The fix is complete and verified. Here's a summary:

## Problem
`has_key`, `has_keys`, and `has_any_keys` lookups build a JSON path via `compile_json_path()`, which interprets any numeric-looking key as an array index (`"1111"` → `$[1111]`). For an object like `{"1111": "bar"}`, the correct path is `$."1111"`, so SQLite/MySQL/Oracle returned no match (PostgreSQL uses the `?` operator with bind parameters, so it was unaffected).

## Changes (`django/db/models/fields/json.py`)

1. **`HasKeyLookup`** — added `compile_json_path_final_key()`, which always compiles the final key as a JSON object key (`.%s` with `json.dumps`), and used it in `as_sql()` after compiling any preceding transforms normally. The final key is the key whose existence is being checked, so it must never be treated as an array index.

2. **`KeyTransformIsNull.as_sqlite` / `as_oracle`** — these internally reuse the "has key" SQL, but the key comes from a `KeyTransform`, where numeric segments *do* mean array indices (e.g. `value__d__0__isnull=False`). Reworked them to build the path from the full transform chain via `compile_json_path()`, preserving the previous array-index behavior instead of inheriting the new object-key semantics.

3. **`KeyTransformExact.as_oracle`** — the `NULL`-value branch now derives its "has key" expression from the `KeyTransform`'s `isnull` lookup (same path-preserving semantics) rather than `HasKey`, so numeric transforms still work there.

## Verification
- Temporary regression tests covering numeric-string keys for all three lookups, nested/`KeyTransform`/`F()` variants, non-matching array indices, and numeric `isnull` on list items: all pass (file removed afterward).
- `.swe-bench/run-tests` (JSONField suite): **87 tests OK** (8 skipped).
- Full `model_fields` app: **428 tests OK**.
- `expressions` + `queries` suites: **614 tests OK** (10 skipped, 3 expected failures).

Only `django/db/models/fields/json.py` is modified; the working tree contains no test changes.