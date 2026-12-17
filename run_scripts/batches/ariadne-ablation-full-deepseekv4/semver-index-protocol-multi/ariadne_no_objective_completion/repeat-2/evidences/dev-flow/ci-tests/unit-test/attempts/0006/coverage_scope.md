# Coverage scope — unit-test attempt 0006

- Required command: `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- Coverage command: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:$test_deps" python3 -m coverage run --rcfile=.coveragerc -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- Scope: `source = semver`, `branch = True`, per `.coveragerc`.
- Test set: `tests/test_index.py` + `tests/test_compare.py` (the same set as the
  required pytest command).
- No numeric coverage threshold is defined by the plan, so `coverage_passed`
  reflects that coverage was measured with no threshold violated.

## Measured values (coverage.py 7.17.5)

- statement coverage (`percent_statements_covered`) = 59.2%
- branch coverage (`percent_branches_covered`) = 41.5%
- combined statement+branch "Cover" column (`percent_covered`) = 55.5%

coverage.py 7.17.5 does not emit a distinct line-granularity percentage in its
JSON totals (it emits `percent_covered`, `percent_statements_covered`, and
`percent_branches_covered`). The `line_coverage_percent` field in the stage
report is therefore mapped to `percent_covered` (55.5%), and the statement
coverage is recorded separately as 59.2%.

`Version.__getitem__` (src/semver/version.py) is fully exercised by the test set
(none of its lines appear in the per-file missing list).
