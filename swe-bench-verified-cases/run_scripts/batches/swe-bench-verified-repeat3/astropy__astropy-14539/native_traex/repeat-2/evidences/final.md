Fixed. Here's a summary:

## Root cause

VLA columns (`P`/`Q` FITS formats, e.g. `QD`) are stored as object arrays (`_VLF`) whose elements are themselves arrays of varying lengths. In `TableDataDiff._diff`, the fallback comparison `np.where(arra != arrb)` was applied to these object arrays. NumPy collapses the ragged element-wise comparison into a single scalar boolean, so `np.where(False)` returns `(array([0]),)` — producing a spurious "row 0 differs" report even when the two files are byte-identical.

## Fix (`astropy/io/fits/diff.py`)

- Added `_vla_values_equal` (`diff.py:58`), which compares two VLA row values one at a time:
  - shape mismatch → different
  - inexact dtypes (float/complex) → tolerance-aware comparison via `where_not_allclose` (NaN/Inf handled consistently with regular float columns)
  - byte vs unicode strings → normalized before comparison
  - otherwise → `np.array_equal`
- In `TableDataDiff._diff` (`diff.py:1478`), object-dtype (VLA) columns are now detected and compared row by row instead of using elementwise array comparison. The existing `P`-format branch is preserved for any non-object data.

## Verification

- Exact issue repro now prints `True` and `printdiff` reports "No differences found."
- Real differences are still detected: varying-length values, differing content, `QD`/`PJ`/`PE`/`QA` columns, in-memory vs. on-disk HDUs, `ignore_fields`, `numdiffs`, and `rtol`/`atol`.
- `.swe-bench/run-tests` → 48 passed; `astropy/utils/tests/test_diff.py` → 18 passed; `test_fitsdiff.py`, `test_nonstandard.py`, `test_convenience.py`, `test_tilde_path.py` → 95 passed, 2 skipped.

Only `astropy/io/fits/diff.py` was changed.