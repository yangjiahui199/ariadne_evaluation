The fix is complete and verified. Summary:

**Root cause:** `Dataset.merge()` delegates to `dataset_merge_method()` (`xarray/core/merge.py`), which passed `other` directly into `merge_core()`. Unlike the top-level `merge()`, it never converted `DataArray` inputs to a `Dataset`, so `coerce_pandas_values()` hit `obj.items()` on a `DataArray` and raised `AttributeError`. Additionally, the `overwrite_vars` logic calls `set(other)`, which for a `DataArray` iterates values instead of variable names.

**Change** (`xarray/core/merge.py:808`): convert a `DataArray` argument to a `Dataset` at the start of `dataset_merge_method()` via `other.to_dataset()`, mirroring the top-level `merge()` behavior. This happens before `overwrite_vars` handling, so `set(other)` sees data variable names. Unnamed DataArrays now raise the standard `ValueError: unable to convert unnamed DataArray to a Dataset without providing an explicit name`, consistent with `xr.merge`.

**Test added** (`xarray/tests/test_merge.py:162`): `TestMergeMethod::test_merge_dataarray` asserts `ds.merge(da)` matches `xr.merge([ds, da])`.

**Verification:**
- `.swe-bench/run-tests` → 22 passed (full `test_merge.py`, including the new test)
- `test_dataset.py -k "merge or update"` → 7 passed
- `test_dataarray.py -k "merge or to_dataset"` → 3 passed
- Manually confirmed the issue's MWE, alignment/coord merging, conflicting-name `MergeError`, unnamed-DataArray `ValueError`, and `overwrite_vars` combinations.