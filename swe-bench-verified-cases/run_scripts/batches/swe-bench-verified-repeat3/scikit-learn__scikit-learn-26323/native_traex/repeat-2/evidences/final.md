Done. The fix is in `sklearn/compose/_column_transformer.py:306`.

## Root cause

`ColumnTransformer.set_output` propagated the output configuration only to the transformers listed in `self.transformers` and to the fitted transformers in `self.transformers_` (which includes the remainder only after fitting). When `set_output(transform="pandas")` was called before `fit_transform` and `remainder` was an estimator, the remainder estimator never received the pandas output config. Its cloned output therefore stayed a numpy array, so `_hstack` failed the `all(hasattr(X, "iloc") ...)` check and fell back to `np.hstack`. That type-promoted the boolean column to integers and skipped `pd.concat` (which preserves dtypes).

## Fix

```python
if self.remainder not in {"passthrough", "drop"}:
    _safe_set_output(self.remainder, transform=transform)
```

This mirrors how the listed transformers are handled (skipping the `"passthrough"`/`"drop"` strings). Because `clone` preserves `_sklearn_output_config`, the fitted remainder clone now produces a DataFrame, letting `_hstack` concatenate all outputs with pandas and preserve dtypes. It also works when `set_output` is called after fitting, since the fitted remainder in `transformers_` is already covered and the original estimator is now covered too.

## Verification

- The issue's reproduction now outputs `a` as `bool` and `b` as `int64` in both cases, matching the expected results.
- Additional checks: `set_output` before/after fit, `transform` after fit, verbose feature-name prefixes (`remainder__b`), reset via `transform="default"`, refitting after `set_output`, and `transform=None` no-op — all pass.
- `.swe-bench/run-tests`: **188 passed**.
- Related suites: `sklearn/utils/tests/test_set_output.py`, `sklearn/compose/tests/`, pipeline set_output tests (**206 passed**), and `sklearn/tests/test_common.py -k set_output_transform` (**156 passed, 14 skipped**).

Only `sklearn/compose/_column_transformer.py` is modified; no test files were touched.