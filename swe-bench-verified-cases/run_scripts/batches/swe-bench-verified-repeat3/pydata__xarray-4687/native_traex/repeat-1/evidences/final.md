Done. The fix is in `xarray/core/computation.py`.

## Change

`xr.where` now accepts a `keep_attrs` parameter and forwards it to `apply_ufunc`:

```python
def where(cond, x, y, keep_attrs=None):
    ...
    keep_attrs = _get_keep_attrs(default=False) if keep_attrs is None else keep_attrs

    return apply_ufunc(
        duck_array_ops.where, cond, x, y,
        join="exact", dataset_join="exact", dask="allowed",
        keep_attrs=keep_attrs,
    )
```

Semantics (documented in the docstring):
- `keep_attrs=True` — attributes from the original xarray inputs are copied (via `apply_ufunc`'s "override" strategy: the first DataArray/Variable/Dataset argument, i.e. `cond` when it carries attrs).
- `keep_attrs=False` — attributes dropped.
- `keep_attrs=None` (default) — respects the global `xr.set_options(keep_attrs=...)` option, falling back to dropping attrs.

This also gives users the choice requested in the issue without changing the default behavior, and `DataArray.where`/`Dataset.where` continue to preserve attrs as before.

## Verification

- Issue examples checked: attrs preserved with `keep_attrs=True` / global option, dropped by default; dtype behavior unchanged (the int8→int64 widening is NumPy promotion, unrelated to attrs).
- Checked DataArray, Variable, and Dataset inputs, plus `keep_attrs` string strategies handled by `apply_ufunc`.
- Ran `.swe-bench/run-tests`: **1753 passed, 703 skipped, 113 xfailed, 8 xpassed** (test_computation.py + test_units.py).
- Only `xarray/core/computation.py` is modified.