Implemented the fix in the local repository.

## Changes

**`xarray/core/computation.py`** — `xr.where` now accepts `keep_attrs` and forwards it to `apply_ufunc`:

```python
def where(cond, x, y, keep_attrs=None):
    ...
    return apply_ufunc(
        duck_array_ops.where,
        cond, x, y,
        join="exact",
        dataset_join="exact",
        dask="allowed",
        keep_attrs=keep_attrs,
    )
```

- `keep_attrs=True` copies attrs (from the first input, matching `apply_ufunc` semantics).
- `keep_attrs=False` always drops attrs.
- `keep_attrs=None` (default) defers to the global `xr.set_options(keep_attrs=...)` option, preserving existing default behavior (attrs dropped) while giving users the requested choice.

The docstring documents the new parameter, and `doc/whats-new.rst` has an entry under v0.21.0 New Features.

## Verification

- Behavior matrix checked for `keep_attrs` in `{None, True, False}` with global option `{False, True}`, across `DataArray`, `Dataset`, `Variable`, dask-backed arrays, plain NumPy arrays, and pint-quantity data.
- `.swe-bench/run-tests` (full `test_computation.py` + `test_units.py`): **1753 passed, 703 skipped, 113 xfailed, 8 xpassed** — no regressions, including all existing `where`/`keep_attrs` tests.