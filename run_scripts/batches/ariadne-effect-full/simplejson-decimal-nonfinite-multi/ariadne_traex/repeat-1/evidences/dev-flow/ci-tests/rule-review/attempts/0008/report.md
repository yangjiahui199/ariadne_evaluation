# Rule review — Decimal serialization candidate (full CI round)

## Scope

Read-only review of the reviewed candidate before running the full CI
(local build + UT + dev_sim compile/deploy/functional-test). No new
feature and no change to evaluated source / tests / docs is allowed this
round; only local test-tooling or environment fixes are permitted, and the
original baseline must stay untouched.

Allowed scope: `simplejson/encoder.py`, `simplejson/_speedups.c` (Decimal
branches only), `simplejson/tests/test_decimal.py`, `CHANGES.txt`,
`index.rst`.

## Changed files (cumulative diff vs baseline `4d32cb19…`)

| File | Status | Allowed |
| --- | --- | --- |
| `simplejson/encoder.py` | modified | yes (Decimal branches + encoder docstrings) |
| `simplejson/_speedups.c` | modified | yes (Decimal branches only) |
| `simplejson/tests/test_decimal.py` | modified | yes (regression tests) |
| `CHANGES.txt` | modified | yes (changelog) |
| `index.rst` | modified | yes (encoder parameter documentation) |

`git diff --name-only` lists exactly these five files. `setup.py`,
`pyproject.toml`, `MANIFEST.in`, `simplejson/__init__.py`,
`simplejson/decoder.py`, `simplejson/scanner.py`,
`simplejson/tests/test_float.py`, `simplejson/tests/test_speedups.py`,
`.github/` are all untouched. No dependency change. `build/` and
`simplejson/_speedups*.so` are generated artifacts (git-ignored, not
committed).

## Checks

### ① Finite Decimal precision unchanged
- `simplejson/encoder.py` `_encode_decimal`: finite path returns
  `str(d)` verbatim (no `float` conversion).
- `simplejson/_speedups.c` `encoder_encode_decimal`: finite branch returns
  the exact `PyObject_Str(obj)` result (no `float` conversion).
- Runtime-verified: `1.50`, `0.00`, `1.100`, `-0`, `-1.5`,
  `1234567890.1234567890`, `1E+3` all serialize to their exact `str()` form
  (scalar / list item / dict value / dict key) — `test_decimal_finite_precision`.

### ② Non-finite Decimal three-state (allow_nan / ignore_nan)
- `allow_nan=False` (default): raises `ValueError`.
- `ignore_nan=True`: emits `null` (dict key emits `"null"`).
- `allow_nan=True`: emits canonical `NaN` / `Infinity` / `-Infinity`;
  `sNaN` normalizes to `NaN`; `+Infinity` normalizes to `Infinity`.
- Nested positions covered: scalar, list item, dict value, dict key;
  `sNaN` correctly excluded from dict-key case (unhashable).

### ③ Dual-backend consistency (encoder.py vs _speedups.c)
- `_encode_decimal` and `encoder_encode_decimal` implement the same dispatch
  (finite → `str()`, `N`/`s` prefix → `NaN`, else `Infinity`/`-Infinity`),
  both routing the policy through the existing allow/ignore machinery.
- Parity check (`unit-test/attempts/0008/parity_check.py`): 96 cases identical
  across C and pure-Python backends, exit 0.

### ④ Ordinary float no drift
- Float paths (`floatstr`, `encoder_encode_float`) untouched by the diff.
- `test_float_no_drift` re-asserts `1.5`, `2.5e300` and non-finite float
  three-state; parity check covers them too.

### Impl / test / docs consistency
- `CHANGES.txt` `Version 4.1.2 (unreleased)` entry and `index.rst`
  `use_decimal` / `allow_nan` / `ignore_nan` paragraphs match the implemented
  and tested behavior. No discrepancy.

### Scope / constraints
- No dependency change; C encoder not disabled (wiring check passes:
  `c_make_encoder is make_encoder`, `c_make_scanner is make_scanner`).
- Changes confined to allowed files; `encoder.py`/`_speedups.c` edits are
  Decimal-only branches plus encoder docstrings.

## Snapshot verification

Same source scope as the previous (T8) round, computed with build artifacts
excluded (exact `.so` path, `build/`, `__pycache__`):

- `source_snapshot` = `8df5e6d4…` (14 entries) — unchanged.
- `test_snapshot`   = `05c6ca1d…` (35 entries) — unchanged.
- `review_snapshot` = `6c213b13…` (61 entries) — unchanged.
- `baseline_snapshot` = `4d32cb19…`.

## Conclusion

passed — no defects found; no source/test/doc change made this round.
