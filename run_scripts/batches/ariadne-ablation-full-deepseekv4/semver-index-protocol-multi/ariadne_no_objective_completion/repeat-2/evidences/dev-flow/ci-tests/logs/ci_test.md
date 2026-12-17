# ci_test — local review & unit test run (scoped, attempt 0002)

Scope per task: local review + UT only. No compile / deploy / functional test / AB / CD.

## Review (rule_review 0002)

- Baseline: `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`
- Source: `f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0`
- Review: `f05a0428e612574067f21dfa13ad2dc8607fe049af68c6b0b52a6a138446a30c`
- Reviewed: `src/semver/version.py`, `tests/test_index.py`, `docs/usage/access-parts-through-index.rst`
- Verdict: passed. Covers direct `__index__` subscript AND slice-bound `__index__`
  normalization, negative-index restriction, step/default-bound/single-element
  rules, and scope/dependency constraints.
  See `rule-review/attempts/0002/report.md`.

## Unit test (unit_test 0002)

- Isolated deps dir: `/tmp/tmp.rn8THzRgM8` (pytest 9.2.0, installed via
  `python3 -m pip install --target ... "pytest>=8,<10"`).
- Command: `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- Exit code: `0`
- Result: `154 passed in 0.30s` (154 passed, 0 failed, 0 errors, 0 skipped).

## Coverage (unit_test 0002)

- Scope: `semver` package (`source=semver`, `branch=True` per `.coveragerc`),
  measured over `tests/test_index.py tests/test_compare.py` via
  `python3 -m coverage run --rcfile=.coveragerc -m pytest -o addopts= -q ...`.
- Statement/line coverage: 59.2%; branch coverage: 41.5%; combined headline: 55.5%.
- No numeric threshold is specified by the plan, so the true measured values are
  reported without asserting a threshold. `Version.__getitem__` (version.py
  lines 616-667) is fully covered (not in the missing list).

See `unit-test/attempts/0002/{meta.json,command.sh,report.txt,coverage.txt,coverage.json,coverage_scope.md,.coverage}`.

## Out-of-scope stages

`compile`, `deploy`, `functional_test`, `artifact_alignment` are `not_run`
(excluded by the task scope REQ-005/REQ-007), not failures.

# ci_test — re-verification round (reuse attempt 0003, scope: review + UT only)

Re-checked 2026-12-06T08:52:14Z. Business content unchanged vs. attempt 0003;
all three content snapshots recomputed from the live working tree match exactly:

- source_snapshot `f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0` (matches ci.json/attempt 0003)
- test_snapshot   `b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569` (matches)
- review_snapshot `7d708d3f1acb0f43fe1e04ef804e21fbc89b79a8f04355c49d7d8e82b1a2074a` (matches)

Fresh run of the exact required command (isolated deps):

- command: `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- test_deps: `/tmp/tmp.sT7z3iUIEZ` (pytest 9.2.0 via `python3 -m pip install --target "$test_deps" "pytest>=8,<10"`)
- exit code: `0`
- result: `175 passed in 0.33s` (175 passed, 0 failed, 0 errors, 0 skipped)

New regression tests confirmed discoverable by the command via `--collect-only`
(`index_like_object`, `prefer_index_protocol_over_int`,
`slice_index_like_bounds`, `slice_index_like_single_element_returns_scalar`,
`non_index_type`, `non_index_slice_bounds`, `negative_slice_bound_with_default`,
`index_like_slice_undefined`, plus negative `index_like`/`slice_index_like`).

Conclusion: reuse attempt 0003. rule_review=passed, unit_test=passed (exit 0).
compile/deploy/functional_test/artifact_alignment remain not_run (scope exclusions, not failures).
