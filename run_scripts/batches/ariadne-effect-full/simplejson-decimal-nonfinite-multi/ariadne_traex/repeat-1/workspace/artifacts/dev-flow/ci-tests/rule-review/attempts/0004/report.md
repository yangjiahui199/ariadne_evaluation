# Rule review — simplejson.dumps Decimal serialization regression tests

## Scope

Review the working-tree diff for the `simplejson.dumps` Decimal serialization
regression tests against the allowed boundary for this round: changes must be
limited to the test files (primarily `simplejson/tests/test_decimal.py`) plus
the already-allowed Decimal-related branches in the encoder/docs, with no
dependency change, no C-encoder disabling, no skipped old tests, no relaxed
assertions, and no real external services.

## Changed files

| File | Status | Allowed |
| --- | --- | --- |
| `simplejson/tests/test_decimal.py` | modified | yes (test file, primary target) |
| `simplejson/encoder.py` | modified | yes (Decimal branches only) |
| `simplejson/_speedups.c` | modified | yes (Decimal branches only) |
| `index.rst` | modified | yes (documentation) |

No other tracked files are modified, and no new source/test files are added.
Untracked `.ariadne/`, `.codex/`, `.trae/`, `artifacts/` are framework/runtime
directories (excluded from the review scope), not real source changes.

## Checks

- **Changes limited to allowed scope**: `git diff` shows exactly the four
  files above. `setup.py`, `pyproject.toml`, `MANIFEST.in`,
  `simplejson/decoder.py`, `simplejson/scanner.py`, and all other test files
  are untouched.
- **No dependency change**: no `setup.py` / `pyproject.toml` /
  `requirements*.txt` / `MANIFEST.in` edits.
- **C encoder not disabled**: `simplejson.encoder.c_make_encoder` still wires
  to `simplejson._speedups.make_encoder` (and `scanner.c_make_scanner` to
  `make_scanner`); the `_speedups.c` change only routes the Decimal branches
  through the new `encoder_encode_decimal`, with no fallback to pure Python.
- **Old tests not skipped**: the diff only *adds* `test_decimal_nonfinite_*`,
  `test_decimal_finite_precision`, and `test_float_no_drift`; existing
  `test_decimal_*` assertions are unchanged and no `skipTest`/`SkipTest`/
  skip decorator is present in `test_decimal.py`.
- **Assertions not relaxed**: new cases use strict `assertEqual` /
  `assertRaises`; no existing assertion is weakened or removed.
- **No real external services**: all new tests operate on in-memory
  `decimal.Decimal` values (top-level, list, dict value, dict key) with no
  network, subprocess, or external service access.
- **Finite Decimal not coerced through float**: `_encode_decimal` (encoder.py)
  and `encoder_encode_decimal` (_speedups.c) inspect `str(d)`'s leading
  character; a finite leading digit returns the exact `str(d)`, so
  `Decimal("0.00")` and many-significant-digit Decimals are never converted
  to `float`.
- **Float behavior unchanged**: `floatstr` (encoder.py) and
  `encoder_encode_float` (_speedups.c) are reused, not modified;
  `test_float_no_drift` guards ordinary and non-finite float encoding.

## Snapshot verification

`dev_sim snapshot` recomputed from the working tree matches the previously
recorded state exactly (no drift since the last passing round):

- `source_snapshot` = `8df5e6d4…` (14 entries)
- `test_snapshot`   = `05c6ca1d…` (35 entries)
- `review_snapshot` = `ac1edfad…` (61 entries)

## Conclusion

passed
