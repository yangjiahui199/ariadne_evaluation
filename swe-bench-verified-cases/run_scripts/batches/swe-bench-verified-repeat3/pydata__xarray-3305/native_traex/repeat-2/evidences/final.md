Done. The fix is complete and verified.

## Root cause

`DataArray.quantile` delegates to `Dataset.quantile` through `_to_temp_dataset()`, which doesn't carry the DataArray's attrs at the dataset level — they live on the variable. `Dataset.quantile` then called `Variable.quantile`, which always constructed a fresh `Variable` with no attrs. So `keep_attrs=True` had no effect for DataArrays.

## Changes

- `xarray/core/variable.py` — `Variable.quantile` now accepts `keep_attrs=None`, resolves it via `_get_keep_attrs(default=False)`, and passes `self._attrs` to the result when enabled (matching `Variable.reduce`'s existing pattern).
- `xarray/core/dataset.py` — `Dataset.quantile` forwards `keep_attrs` to each `var.quantile(...)`, so variable attrs (including a DataArray's attrs when going through the temp dataset) are preserved.

No test files were modified.

## Verification

- Exact MCVE now returns `OrderedDict([('units', 'K')])`.
- `keep_attrs=False`/default still drops attrs; global `xr.set_options(keep_attrs=True)` works; Dataset attrs and variable attrs both honored; groupby quantile preserves attrs.
- `.swe-bench/run-tests` (full `test_dataarray.py`): **640 passed, 27 skipped, 2 xpassed**.
- Full `test_dataset.py`, `test_variable.py`, `test_groupby.py`: **1100 passed**, with 5 cftime failures that I confirmed also fail on the untouched baseline (cftime version incompatibility, unrelated to this change).

Working tree contains only the two source-file modifications.