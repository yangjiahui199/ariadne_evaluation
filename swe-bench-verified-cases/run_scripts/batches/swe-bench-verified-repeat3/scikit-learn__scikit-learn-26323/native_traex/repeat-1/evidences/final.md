The fix is complete.

## Root cause

`ColumnTransformer.set_output` only propagated the output configuration to estimators in `self.transformers` and `self.transformers_`. When `set_output(transform="pandas")` was called **before** fitting, the `remainder` estimator (e.g. `VarianceThreshold()`) was never configured. Its output therefore stayed a NumPy array, so the `all(hasattr(X, "iloc") ...)` check in `_hstack` failed and the fallback `np.hstack` silently coerced the boolean column to integers.

## Change

`sklearn/compose/_column_transformer.py:275-309` — `set_output` now also configures the `remainder` when it is an estimator (not `"passthrough"`/`"drop"`), and the docstring reflects this:

```python
if self.remainder not in {"passthrough", "drop"}:
    _safe_set_output(self.remainder, transform=transform)
```

Since `clone` preserves `_sklearn_output_config`, configuring the unfitted remainder propagates to the fitted clone used during `fit_transform`/`transform`.

## Verification

- The issue's reproduction now produces identical, dtype-preserving DataFrames for both variants (`a` stays `bool`, `b` stays `int64`).
- Checked `set_output` before/after fitting, `transform` vs `fit_transform`, `verbose_feature_names_out` on/off, and `remainder` = `"passthrough"`/`"drop"` — all behave correctly.
- `.swe-bench/run-tests` (full `test_column_transformer.py`): **188 passed**.
- Full `sklearn/compose/tests`: **205 passed**.
- `sklearn/utils/tests/test_set_output.py`: **16 passed**.

Only `sklearn/compose/_column_transformer.py` was modified; no test files were touched.