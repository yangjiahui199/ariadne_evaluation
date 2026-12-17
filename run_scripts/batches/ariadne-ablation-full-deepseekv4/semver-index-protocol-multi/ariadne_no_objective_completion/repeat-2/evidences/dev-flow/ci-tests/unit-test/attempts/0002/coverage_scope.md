# Coverage scope (unit_test attempt 0002)

- Instrument: `coverage.py` 7.17.5 (system), run via `python3 -m coverage run`.
- Config: `.coveragerc` (project-established) — `[run] source = semver`,
  `[run] branch = True`, `[report] show_missing = true`.
- Measured scope: the entire importable `semver` package (`src/semver/`),
  7 modules: `__about__`, `__init__`, `__main__`, `_deprecated`, `_types`,
  `cli`, `version`.
- Trigger test set: `tests/test_index.py tests/test_compare.py` (the exact set
  specified by the plan), run with `-o addopts=` to disable `.pytest.ini`
  doctest/coverage addopts.
- Coverage threshold: none specified by the current plan (REQ-005/REQ-007 do not
  define a numeric threshold). Values below are the true measured coverage, not
  asserted against any threshold.

## Measured totals (whole-package scope)

| Metric | Value |
| --- | --- |
| statements (`num_statements`) | 490 |
| covered lines (`covered_lines`) | 290 |
| missed lines (`missing_lines`) | 200 |
| **line/statement coverage** (`percent_statements_covered`) | **59.2%** |
| branches (`num_branches`) | 130 |
| covered branches (`covered_branches`) | 54 |
| partial branches (`num_partial_branches`) | 8 |
| **branch coverage** (`percent_branches_covered`) | **41.5%** |
| combined headline (`percent_covered`) | 55.5% |

Note: coverage.py reports statement coverage at executable-line granularity, so
line coverage == statement coverage == 59.2%.

## Changed-method coverage

The changed method `Version.__getitem__` (src/semver/version.py, lines 616-667)
is fully covered: none of lines 616-667 appear in the per-file `missing` list for
`version.py`, and the new direct-subscript + slice-bound normalization branches
are exercised by the added `IndexLike` / `IndexAndIntLike` regressions in
`tests/test_index.py`.

## Raw evidence

- `coverage.txt` — `python3 -m coverage report -m` output.
- `coverage.json` — `python3 -m coverage json` output.
- `.coverage` — raw coverage data file (SQLite).
