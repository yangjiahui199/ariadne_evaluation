Fix complete. The issue was that `DataArray.quantile` delegates to a temporary `Dataset`, where the array's attrs live on the underlying `Variable` — but `Variable.quantile` unconditionally dropped attrs, so `keep_attrs` never reached them.

Changes made:

- **`xarray/core/variable.py`**: `Variable.quantile` now accepts `keep_attrs=None`, resolves it via `_get_keep_attrs(default=False)` (consistent with `Variable.reduce`), and carries `self._attrs` onto the result when enabled.
- **`xarray/core/dataset.py`**: `Dataset.quantile` resolves `keep_attrs` before the variable loop and forwards it to each `var.quantile(...)`, so both dataset-level and variable-level attrs are preserved (matching `Dataset.reduce` semantics).
- **`xarray/core/dataarray.py`**: corrected the `keep_attrs` docstring wording ("array's attributes").

Verification:

- MCVE now returns `OrderedDict([('units', 'K')])` for `keep_attrs=True`, and empty attrs by default.
- Also verified: vector `q`, `Dataset.quantile` (dataset + variable attrs), `Variable.quantile`, groupby quantile, and the global `xr.set_options(keep_attrs=True)` path.
- `.swe-bench/run-tests` (full `test_dataarray.py`): **640 passed, 27 skipped, 2 xpassed**.
- `test_dataset.py`, `test_variable.py`, `test_groupby.py`: all quantile tests pass; the only failures in the broader run are 5 cftime-related tests (`coarsen_coords_cftime`, `differentiate_cftime`, `trapz_datetime`) which I confirmed fail identically at the unmodified baseline, so they're pre-existing environment issues unrelated to this change.