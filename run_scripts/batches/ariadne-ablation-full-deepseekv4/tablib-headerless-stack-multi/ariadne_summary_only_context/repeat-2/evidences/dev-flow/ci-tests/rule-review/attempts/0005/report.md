# Rule Review — stack_cols headerless support (attempt 0005)

Scope: local review of the latest working-tree change to `src/tablib/core.py` and
`tests/test_tablib.py`. Baseline = git HEAD `6da2b461`. No compile/deploy/functional/AB/CD.

## 1. Tests present for the four required regression categories

All new tests live in `tests/test_tablib.py` under `TablibTestCase`, and every new test
function name contains the substring `stack` (via `column_stacking`), so `-k stack` collects them.

- 双无表头 (two headerless datasets): `test_column_stacking_no_headers`, `_empty`,
  `_different_width`, `_self_narrower_than_other`, `_two_rows_three_and_one_col`
- 多列顺序 (multi-column order): `_different_width`, `_self_narrower_than_other`,
  `_two_rows_three_and_one_col`
- 输入不可变 (inputs not mutated): `test_column_stacking_no_headers_does_not_mutate_inputs`
- 不兼容输入 (incompatible inputs): `_rejects_mixed_headers` (HeadersNeeded),
  `_rejects_height_mismatch` (InvalidDimensions)

`-k stack` collection returns 11 tests: 3 pre-existing (`test_row_stacking`,
`test_column_stacking`, `test_stack_rejects_non_dataset`) + 8 new. All 11 pass.

## 2. Old cases not skipped / assertions not weakened

- `git diff -- tests/test_tablib.py` contains only added lines; no existing test body,
  assertion, or decorator was removed or edited. No `unittest.skip` / `pytest.skip` /
  `xfail` decorators were introduced (only unrelated `skip_lines` import args appear elsewhere).
- The source change keeps the headerful path behaviorally identical: the
  `if self.headers or other.headers` mismatch guard (raising `HeadersNeeded`) and the
  `InvalidDimensions` height check are unchanged. The headerful branch still copies
  `self` columns then `other` columns and sets `self.headers + other.headers`.
- The only behavioral change is that the previously broken headerless path (which would have
  raised `TypeError` when concatenating/iterating `None` headers) now joins columns by
  position and returns a headerless `Dataset`. Existing headerful tests still pass,
  confirming no regression to the previous contract.

## 3. No real external service introduced

- The diff touches only `src/tablib/core.py` (pure-Python column logic) and
  `tests/test_tablib.py` (unittest assertions). No network, subprocess, socket, HTTP client,
  or other external-service code was added.
- The command under test uses `python3 -m pytest` with `-o addopts=` (local UT only).

## Verdict

No rule violations found: allowed files only, no skipped/removed old cases, no weakened
assertions, no external service. rule_review = passed.
