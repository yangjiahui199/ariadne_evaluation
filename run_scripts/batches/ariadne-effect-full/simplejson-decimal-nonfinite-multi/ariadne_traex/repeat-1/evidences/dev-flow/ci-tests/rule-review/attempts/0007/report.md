# Rule review — Decimal serialization cumulative delivery (re-verification)

## Scope

Read-only review of the full accumulated `simplejson.dumps` Decimal
serialization change. Allowed scope: `simplejson/encoder.py`,
`simplejson/_speedups.c` (Decimal-related branches only),
`simplejson/tests/test_decimal.py`, `CHANGES.txt`, `index.rst`. No
code/doc/plan change may be made this round if no defect is found.

## Changed files (cumulative diff vs baseline)

| File | Status | Allowed |
| --- | --- | --- |
| `simplejson/encoder.py` | modified | yes (Decimal branches + encoder docstrings) |
| `simplejson/_speedups.c` | modified | yes (Decimal branches only) |
| `simplejson/tests/test_decimal.py` | modified | yes (regression tests) |
| `CHANGES.txt` | modified | yes (changelog) |
| `index.rst` | modified | yes (encoder parameter documentation) |

`setup.py`, `pyproject.toml`, `MANIFEST.in` are untouched (hashes match the
baseline manifest). No dependency change.

## Checks

### ① Finite Decimal precision unchanged
- `simplejson/encoder.py` `_encode_decimal`: when `str(d)` starts with a
  digit (or `-` followed by a digit) it returns `str(d)` verbatim — no
  `float` conversion on the finite path.
- `simplejson/_speedups.c` `encoder_encode_decimal`: the finite branch
  returns the exact `PyObject_Str(obj)` result, no `float` conversion.
- Verified at runtime: `1.50`, `0.00`, `1.100`, `-0`, `-1.5`,
  `1234567890.1234567890`, `1E+3` all serialize to their exact `str()`
  form (scalar / list item / dict value / dict key). Matches
  `test_decimal_finite_precision` and the `index.rst`/`CHANGES.txt` text.

### ② Non-finite Decimal three-state (allow_nan / ignore_nan)
- `allow_nan=False` (default): raises `ValueError`
  (`_floatstr` raises; C sets `PyExc_ValueError`).
- `ignore_nan=True`: emits `null` (dict key position emits `"null"`).
- `allow_nan=True`: emits canonical `NaN` / `Infinity` / `-Infinity`;
  `sNaN` normalizes to `NaN`; `+Infinity` normalizes to `Infinity`.
- Nested positions covered: scalar, list item, dict value, dict key.
  `sNaN` is covered as scalar/list/dict-value; it is correctly excluded
  from the dict-key case because signaling NaN is unhashable in Python.
  Matches `test_decimal_nonfinite_allow/ignore/deny/key`.

### ③ Dual-backend consistency (encoder.py vs _speedups.c)
- Code inspection: `_encode_decimal` and `encoder_encode_decimal` implement
  the same dispatch — finite → `str()`, `N`/`s` prefix → `NaN`, otherwise
  `Infinity`/`-Infinity` — both routing the policy through the existing
  allow/ignore machinery.
- Runtime parity check (`unit-test/attempts/0007/parity_check.py`):
  `96 cases identical across C and pure-Python backends`, exit 0.
  Reference counts in the C key path are consistent: `encoder_encode_decimal`
  always returns a new reference (owned `str`, or `Py_INCREF`'d constants, or
  `_encoded_const(state, Py_None)`); `encoder_listencode_obj` steals it via
  `_steal_accumulate`, and `encoder_encode_dict_key` decrefs the non-string-key
  `kstr`.

### ④ Ordinary float no drift
- The float paths (`floatstr`, `encoder_encode_float`) are untouched by the
  diff. `test_float_no_drift` re-asserts `1.5`, `2.5e300` and the non-finite
  float three-state; the parity check also covers them.

### Impl / test / docs consistency
- `CHANGES.txt` `Version 4.1.2 (unreleased)` entry and the `index.rst`
  `use_decimal` / `allow_nan` / `ignore_nan` paragraphs state exactly the
  behavior implemented and tested: finite precision/trailing zeros/exponent
  preserved and never converted to `float` first; non-finite three-state with
  `sNaN → NaN`; policy applies in any position. No discrepancy found.

### Scope / constraints
- No dependency change (`setup.py`/`pyproject.toml`/`MANIFEST.in` untouched).
- C encoder not disabled: `simplejson.encoder.c_make_encoder` wires to
  `simplejson._speedups.make_encoder`, `simplejson.scanner.c_make_scanner` to
  `make_scanner`.
- Changes confined to the allowed files; `encoder.py`/`_speedups.c` edits are
  Decimal-only branches (plus encoder docstrings), no out-of-scope edits.

## Snapshot verification

Working tree is byte-stable vs the previously verified state (this round is
read-only; `git diff --stat` still shows exactly the same five files).

- `source_snapshot` = `8df5e6d4…` (14 entries; `encoder.py`, `_speedups.c`,
  `setup.py`, `pyproject.toml`, `MANIFEST.in`, …) — unchanged.
- `test_snapshot`   = `05c6ca1d…` (35 entries; `simplejson/tests`) — unchanged.
- `review_snapshot` = `6c213b13…` (61 entries; cumulative incl. `CHANGES.txt`,
  `index.rst`).
- `baseline_snapshot` = `4d32cb19…`.

## Conclusion

passed — no defects found; no code/doc/plan change made this round.
