The fix is complete and verified.

## Root cause
In `IsolationForest.fit`, `X` is validated and converted to an ndarray (which records `feature_names_in_`). When `contamination != "auto"`, `fit` then called the public `score_samples(X)`, which ran `_validate_data(..., reset=False)` a second time on the now-nameless ndarray — triggering `X does not have valid feature names, but IsolationForest was fitted with feature names`.

## Change
`sklearn/ensemble/_iforest.py`:
- Added a private `_score_samples(X)` that performs scoring without validation.
- `score_samples(X)` now validates input, then delegates to `_score_samples`.
- `fit` uses `_score_samples(X)` on the already-validated array, avoiding redundant validation and the spurious warning.

Added a regression test `test_iforest_dataframe_feature_names` in `sklearn/ensemble/tests/test_iforest.py` reproducing the issue's DataFrame example.

## Verification
- Full `.swe-bench/run-tests` suite: **22 passed**.
- Issue reproducer runs with `-W error::UserWarning` without raising.
- Legitimate behavior preserved: `predict` with an ndarray after DataFrame fit still emits the feature-name warning, and mismatched DataFrame columns still raise `ValueError`.