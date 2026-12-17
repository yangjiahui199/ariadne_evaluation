Implemented the fix.

## Change

`django/db/backends/postgresql/client.py:35` — `settings_to_cmd_args_env()` now appends the caller-supplied `parameters` before the database name, so psql receives options in the required order:

```python
if port:
    args += ["-p", str(port)]
args.extend(parameters)
if dbname:
    args += [dbname]
```

Verified the issue's example now produces `['psql', '-c', 'select * from some_table;', 'some_database']` instead of putting the dbname first.

Updated `tests/dbshell/test_postgresql.py::test_parameters` to expect the corrected ordering `["psql", "--help", "dbname"]`.

## Verification

- `.swe-bench/run-tests`: 10 tests, OK (1 skipped — requires a live PostgreSQL connection)
- Full `dbshell` suite: 26 tests, OK (5 skipped)

All other behavior (host/port/user options, service, SSL, passfile, password env handling) is unchanged.