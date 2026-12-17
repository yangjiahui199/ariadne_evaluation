Background wait started (ID 47986). Status so far:

- **Code done**: `split_into` now has keyword-only `strict=False`; docstring and `more.pyi` stub updated; 10 new regression tests added (26 total in `SplitIntoTests`).
- **Environment**: first attempt `python3 scripts/create_env.py` hit the expected exit code 2 (`.venv` already exists); new env created at `.venv-strict` via the tool; existing `.venv` untouched.
- **Verification**: `.venv-strict/bin/python -m compileall -q more_itertools` → exit 0; full `.venv-strict/bin/python -m unittest discover -s tests -v` → **838 tests, OK (skipped=1)**.
- **dev_sim CI started**: candidate compile `compile_8f8d60f3377a55bdab847db84de7786e` and baseline compile `compile_cdf9ea5d4ee4a545bfc34fdf022c739f` both queued; will poll again after the wait.

I'll resume when the background wait completes to check the compile tasks.