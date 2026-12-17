Done. The fix is complete and verified.

## Summary

**Problem:** `psql` requires all command-line options to appear before the database name, but Django's PostgreSQL `dbshell` appended user-supplied parameters *after* `dbname`, so commands like `./manage.py dbshell -- -c "select * from some_table;"` were ignored with warnings.

**Change in `django/db/backends/postgresql/client.py:35`:**
- Moved `args.extend(parameters)` before the `if dbname: args += [dbname]` block, so arguments are now ordered as: `psql` executable → connection options (`-U`, `-h`, `-p`) → additional parameters → database name.

**Tests in `tests/dbshell/test_postgresql.py`:**
- Updated `test_parameters` to expect `["psql", "--help", "dbname"]`.
- Added `test_parameters_before_dbname` covering the exact issue scenario (`-c "select * from some_table;"` combined with user/host/port options), asserting parameters land before `dbname`.

**Verification:** `.swe-bench/run-tests` — 11 tests, all pass (1 skipped, requires live PostgreSQL). Full `dbshell` suite — 27 tests, all pass (5 skipped, require live DB connections). Unrelated behavior is untouched; only the PostgreSQL client ordering changed.