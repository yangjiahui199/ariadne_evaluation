Fixed. Summary:

## Root cause
`ColumnTransformer.set_output` propagated the output configuration only to estimators in `self.transformers` and `self.transformers_`. The `remainder` estimator (when not `"passthrough"`/`"drop"`) was never configured, so it kept returning a numpy array while the other sub-transformers returned DataFrames. In `_hstack`, `all(hasattr(X, "iloc") for X in Xs)` then failed and the outputs were `np.hstack`-ed, silently converting the boolean column to integers.

## Change (`sklearn/compose/_column_transformer.py:275`)
- `set_output` now also calls `_safe_set_output` on `self.remainder` when it is an estimator, and the docstring was updated to mention `remainder`.
- This covers both ordering cases: before fitting, the configuration is set on the original remainder estimator and preserved through `clone` (which copies `_sklearn_output_config`); after fitting, the fitted remainder in `transformers_` was already handled.

## Verification
- The issue's reproduction now prints `a` as `bool` (`True/False`) and `b` as `int`, identical to the two-transformer variant.
- Additional checks passed: `set_output` before `fit`, after `fit`, resetting to `"default"`, and unchanged `"passthrough"`/`"drop"` behavior.
- `.swe-bench/run-tests`: **188 passed** in `sklearn/compose/tests/test_column_transformer.py`.
- `sklearn/utils/tests/test_set_output.py`: 16 passed; compose + relevant common checks: 421 passed (2 unrelated xpassed).