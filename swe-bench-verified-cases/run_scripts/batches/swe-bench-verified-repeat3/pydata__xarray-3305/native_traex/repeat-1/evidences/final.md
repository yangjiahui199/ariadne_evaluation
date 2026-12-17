Fixed. `DataArray.quantile(..., keep_attrs=True)` now preserves attrs.

## Root cause
- `Variable.quantile` always constructed the result without attrs.
- A `DataArray`'s attrs live on its underlying `Variable`; `DataArray.quantile` converts to a temp `Dataset` (whose own `attrs` are empty), so `Dataset.quantile`'s `keep_attrs` only affected dataset-level attrs and never the variable attrs.

## Changes
- `xarray/core/variable.py:1595` — added `keep_attrs=None` to `Variable.quantile`; resolves the global `keep_attrs` option (default `False`) and carries `self._attrs` to the result when enabled.
- `xarray/core/dataset.py:4755` — `Dataset.quantile` resolves `keep_attrs` before the variable loop and forwards it to each `var.quantile(...)`, so per-variable attrs are kept consistently with `Dataset.reduce`.

## Verification
- MCVE now returns `OrderedDict([('units', 'K')])`; default behavior still drops attrs.
- Also verified: vector `q`, `Dataset` variable/dataset attrs, global `xr.set_options(keep_attrs=...)`, and `groupby().quantile(..., keep_attrs=True)`.
- `.swe-bench/run-tests` (full `test_dataarray.py`): **640 passed, 27 skipped, 2 xpassed**.
- Full `test_variable.py`, `test_dataset.py`, `test_groupby.py`: 1100 passed; the only 5 failures are pre-existing cftime environment failures, confirmed identical on the unmodified baseline via `git stash`.