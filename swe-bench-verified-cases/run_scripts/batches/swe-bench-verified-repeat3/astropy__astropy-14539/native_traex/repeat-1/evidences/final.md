Fixed. The change is in `astropy/io/fits/diff.py`.

## Root cause

`TableDataDiff._diff` only treated columns as VLAs when `"P" in col.format`. The newer 64-bit VLA descriptor format uses `Q` (e.g. `QD`, written by `format='QD'`), so those columns fell through to `np.where(arra != arrb)`. Comparing object arrays holding numpy arrays of different lengths does not work elementwise: NumPy returns a scalar `True` (with a `DeprecationWarning`), so identical files were reported as different.

## Fix

- VLA detection now covers both `P` and `Q` format codes (`astropy/io/fits/diff.py:1472`).
- Added `_vla_rows_equal` (`astropy/io/fits/diff.py:58`), which compares VLA rows by:
  - shape equality (differing lengths/shapes are a real difference instead of being broadcast away or raising `ValueError`),
  - `np.allclose` with `rtol`/`atol` for inexact dtypes (consistent with existing float behavior),
  - `np.array_equal` for integer/string/bool dtypes.

This also fixes related edge cases: mismatched VLA shapes previously raised `ValueError` or were silently treated as equal, and string VLAs previously raised `TypeError`.

## Verification

- Original reproducer now prints `True` / `No differences found.`
- Differing `QD`/`PD` VLA data is reported at the correct rows, including length mismatches, and respects `rtol`/`atol`.
- `.swe-bench/run-tests`: 48 passed.
- Full `astropy/io/fits/tests` suite (excluding `test_fitstime.py`): 962 passed, 25 skipped, 5 xfailed. The single `test_fitstime.py` failure is unrelated — it's caused by the offline environment's expired leap-second file (`IERSStaleWarning`).