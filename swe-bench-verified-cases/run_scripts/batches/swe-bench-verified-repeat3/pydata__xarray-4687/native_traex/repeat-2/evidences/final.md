The fix is complete. Summary of what I changed:

## Change: `xarray/core/computation.py`

`xr.where` now accepts a `keep_attrs` argument and forwards it to `apply_ufunc`:

- **`keep_attrs=True`** — attributes are copied from the input objects to the result (including per-variable attrs for `Dataset` inputs).
- **`keep_attrs=False`** — result has no attributes.
- **`keep_attrs=None`** (default) — uses the global `keep_attrs` option, which defaults to dropping attributes as before.

Because `cond` is typically derived (e.g. `da > 0`) and has no attrs of its own, the implementation picks attributes from the first input that actually carries them (checked in argument order), rather than only looking at `cond`. This makes the reported case work:

```python
da = xr.DataArray(1)
da.attrs["foo"] = "bar"
xr.where(da == 0, -1, da, keep_attrs=True).attrs  # {'foo': 'bar'}
```

## Verification

- `.swe-bench/run-tests`: **1753 passed, 703 skipped, 113 xfailed, 8 xpassed** (test_computation.py + test_units.py)
- Additional `-k where` runs across `test_dataarray.py`, `test_dataset.py`, `test_variable.py`: **8 passed**
- Verified ad-hoc: default drops attrs, `keep_attrs=True` preserves attrs from `x`/`y`/`cond`, global `set_options(keep_attrs=True)` is honored, explicit `keep_attrs` overrides the global option, and both `DataArray`, `Variable`, and `Dataset` (dataset-level and per-variable attrs) are handled.

Only `xarray/core/computation.py` is modified; no test files were touched.