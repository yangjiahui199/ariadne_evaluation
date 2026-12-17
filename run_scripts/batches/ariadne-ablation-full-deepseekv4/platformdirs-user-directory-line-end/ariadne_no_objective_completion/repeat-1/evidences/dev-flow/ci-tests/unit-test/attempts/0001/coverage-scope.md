# Unit test coverage scope

- coverage command: `PYTHONPATH="src:$test_deps" python3 -m coverage run --source=src/platformdirs -m pytest -q tests/test_unix.py`
- measurement: real coverage of the business source `src/platformdirs` under the task-specified unit test command `pytest -q tests/test_unix.py`.
- unit under test for this stage: `src/platformdirs/unix.py` (the only production file changed by this candidate).

## Real measured coverage (statement)

- `src/platformdirs/unix.py`: 236/237 statements = 99.58% (the single missed statement is line 425, the `win32`-only early return in `_runtime_dir_parent_problem`, unreachable on Linux).
- Whole `src/platformdirs` under `tests/test_unix.py` alone: 60.76% (windows/android/ios/__main__/testing/pytest_plugin modules are not imported by the unix-focused unit tests; expected).

The task/plan (acc-10) specifies no coverage threshold; the gate for this stage is the unit test command exiting 0. Real statement coverage of the module under test is 99.58%.
