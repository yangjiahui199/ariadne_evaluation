# unit_test 0001 — passed

## Commands & results (temp HOME/XDG_CONFIG_HOME fixtures used by tests)
- `python3 -m compileall -q src/platformdirs` → exit 0
- `PYTHONPATH=src:<temp-deps> python3 -m pytest -q tests/test_unix.py` → **875 passed** (exit 0)
- `PYTHONPATH=src:<temp-deps> python3 -m pytest -q tests/test_unix.py tests/test_api.py` → **1279 passed, 11 skipped** (exit 0)

## Coverage (platformdirs.unix)
- Statements: 236, covered 235 (99.29%)
- Branches: 44, covered 43 (97.73%)
- Project threshold `[tool.coverage] report.fail_under = 76` → reached (99.29%)
- Raw coverage JSON saved as `coverage.json`.

## Backslash regression cases (in test_user_dirs_read_like_xdg_user_dir)
- unquoted-backslash-ends-file (EOF literal)
- unquoted-backslash-newline-ends-file (LF)
- unquoted-absolute-backslash-ends-file (EOF literal)
- unquoted-absolute-backslash-newline-ends-file (LF)
- unquoted-backslash-crlf-ends-file ($HOME CRLF)
- unquoted-absolute-backslash-crlf-ends-file (absolute CRLF)
- unquoted-backslash-newline-keeps-next-entry (no swallowed next record)
