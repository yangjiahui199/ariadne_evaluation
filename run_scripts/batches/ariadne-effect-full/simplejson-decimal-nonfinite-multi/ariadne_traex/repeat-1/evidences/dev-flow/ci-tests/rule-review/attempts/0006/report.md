# Rule review — Decimal serialization user-facing documentation (re-verification)

## Scope

Review the working-tree diff for this round, which must be limited to
user-facing documentation (`CHANGES.txt` and `index.rst`). No implementation
code, no test code, no dependency change, no C-encoder disabling.

## Changed files (this round)

| File | Status | Allowed |
| --- | --- | --- |
| `CHANGES.txt` | modified | yes (changelog) |
| `index.rst` | modified | yes (encoder parameter documentation) |

`simplejson/encoder.py`, `simplejson/_speedups.c`, and
`simplejson/tests/test_decimal.py` are unchanged this round. Their
working-tree edits pre-date this documentation-only round and are byte-stable
(see snapshot verification below). No `setup.py` / `pyproject.toml` /
`MANIFEST.in` change.

## Checks

- **Documentation-only scope**: the round's diff touches only `CHANGES.txt`
  and `index.rst`; implementation and test files are untouched.
- **No dependency change**: `setup.py` / `pyproject.toml` / `MANIFEST.in`
  hashes match the baseline manifest (no manifest/requirements edits).
- **C encoder not disabled**: `simplejson.encoder.c_make_encoder` wires to
  `simplejson._speedups.make_encoder` and `simplejson.scanner.c_make_scanner`
  to `make_scanner` (wiring check passed).
- **Finite Decimal precision documented and verified**: `index.rst`
  `use_decimal` states finite Decimals keep full precision, trailing zeros
  and the exponent and are never converted to `float`, with `1.50` / `0.00` /
  `1E+3` examples. Runtime spot-check confirmed `1.50`, `0.00`, `1E+3`,
  `1.100`, `-0` and `1234567890.1234567890` serialize to their exact
  `str()` form.
- **Non-finite three-state documented and verified**: `allow_nan=False`
  raises `ValueError`, `ignore_nan=True` emits `null`, `allow_nan=True`
  emits `NaN` / `Infinity` / `-Infinity` with `sNaN` normalized to `NaN`;
  nested positions (list item, dict value, dict key) and `sNaN` are covered
  by the new example block and confirmed at runtime.
- **No real external services**: documentation change only.

## Snapshot verification

`dev_sim snapshot` recomputed from the working tree:

- `source_snapshot` = `8df5e6d4…` (14 entries, unchanged — no code change)
- `test_snapshot`   = `05c6ca1d…` (35 entries, unchanged — no test change)
- `review_snapshot` = `6c213b13…` (61 entries; only `CHANGES.txt` and
  `index.rst` changed vs the previous round `ac1edfad…`)
- `baseline_snapshot` = `4d32cb19…` (61 entries; cumulative diff vs baseline
  is exactly 5 files: `CHANGES.txt`, `index.rst`, `simplejson/_speedups.c`,
  `simplejson/encoder.py`, `simplejson/tests/test_decimal.py` — the latter
  three are pre-existing edits from earlier rounds, unchanged this round).

## Conclusion

passed
