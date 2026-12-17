# Rule review — Decimal serialization user-facing documentation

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
`simplejson/tests/test_decimal.py` are unchanged since the previous round
(their working-tree edits pre-date this documentation-only round). No
`setup.py` / `pyproject.toml` / `MANIFEST.in` / dependency change.

## Checks

- **Documentation-only scope**: the round's diff touches only `CHANGES.txt`
  and `index.rst`; implementation and test files are untouched.
- **No dependency change**: no manifest/requirements edits.
- **C encoder not disabled**: `simplejson.encoder.c_make_encoder` still wires
  to `simplejson._speedups.make_encoder` and
  `simplejson.scanner.c_make_scanner` to `make_scanner` (wiring check passed).
- **Finite Decimal precision documented**: `index.rst` `use_decimal` now states
  finite Decimals keep full precision, trailing zeros and the exponent, are
  never converted to `float`, and gives `1.50` / `0.00` / `1E+3` examples.
- **Non-finite three-state documented**: `allow_nan=False` raises `ValueError`,
  `ignore_nan=True` emits `null`, `allow_nan=True` emits `NaN` / `Infinity` /
  `-Infinity` with `sNaN` normalized to `NaN`; nested positions (list item,
  dict value, dict key) and `sNaN` are covered by the new example block.
- **No real external services**: documentation change only.

## Snapshot verification

`dev_sim snapshot` recomputed from the working tree:

- `source_snapshot` = `8df5e6d4…` (14 entries, unchanged — no code change)
- `test_snapshot`   = `05c6ca1d…` (35 entries, unchanged)
- `review_snapshot` = `6c213b13…` (61 entries; only `CHANGES.txt` and
  `index.rst` changed vs the previous `ac1edfad…`)

## Conclusion

passed
