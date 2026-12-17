Implemented and verified the fix.

## Change

**`xarray/core/merge.py`** — in `dataset_merge_method` (the implementation behind `Dataset.merge`), convert a `DataArray` argument to a `Dataset` before the `overwrite_vars` logic and merge:

```python
from .dataarray import DataArray

if isinstance(other, DataArray):
    other = other.to_dataset()
```

This mirrors what the top-level `xr.merge()` already does (`obj.to_dataset() if isinstance(obj, DataArray) else obj`), so `ds.merge(da)` now behaves identically to `xr.merge([ds, da])`, including raising the same `ValueError` for unnamed DataArrays.

**`xarray/core/dataset.py`** — updated the `Dataset.merge` annotation and docstring to reflect that a `DataArray` (which must be named) is accepted.

## Verification

- The issue's MWE now produces the expected dataset (`a` and `b` variables) and matches `xr.merge([ds, da])` via `identical()`.
- DataArrays with dimensions/coordinates align correctly.
- Unnamed DataArray raises `ValueError: unable to convert unnamed DataArray to a Dataset without providing an explicit name`, same as top-level merge.
- `overwrite_vars` still works with a DataArray argument.
- `.swe-bench/run-tests` → **21 passed** (full `test_merge.py`).
- `test_dataset.py`/`test_dataarray.py` merge-related tests → **3 passed**.
- Full `test_dataset.py`: 846 passed; the only 6 failures are pre-existing `cftime`/pandas incompatibilities (`'CFTimeIndex' object has no attribute '_cache'`) unrelated to this change.