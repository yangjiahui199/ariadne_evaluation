# Rule review — Decimal serialization regression tests

## Scope

Review the working-tree diff for the Decimal serialization regression
tests, relative to the allowed boundary.

## Changed files

| File | Status | Allowed |
| --- | --- | --- |
| `simplejson/tests/test_decimal.py` | modified | yes (test file, primary target) |
| `simplejson/encoder.py` | modified | yes (Decimal branches only) |
| `simplejson/_speedups.c` | modified | yes (Decimal branches only) |
| `index.rst` | modified | yes (documentation) |

## Checks

- **No forbidden paths**: `setup.py`, `pyproject.toml`, `MANIFEST.in`,
  `simplejson/decoder.py`, `simplejson/scanner.py`,
  `simplejson/tests/test_float.py`, `simplejson/tests/test_speedups.py`,
  `.github/` are all untouched.
- **No dependency change**: no `pyproject.toml` / `setup.py` /
  requirements changes.
- **C encoder not disabled**: `simplejson.encoder.c_make_encoder` still
  wires to `simplejson._speedups.make_encoder`; wiring check passes.
- **No float drift**: `floatstr` (encoder.py) and
  `encoder_encode_float` (_speedups.c) are only reused, not modified;
  `test_float_no_drift` guards ordinary and non-finite float encoding.
- **Finite Decimal not coerced through float**: `_encode_decimal` /
  `encoder_encode_decimal` inspect `str(d)`'s leading character; a finite
  leading digit returns the exact `str(d)`, so `Decimal("0.00")` and
  many-significant-digit Decimals are never converted to `float`.
- **Old tests preserved**: existing `test_decimal_*` assertions unchanged;
  no `skipTest` added to the Decimal cases.

## Conclusion

passed
