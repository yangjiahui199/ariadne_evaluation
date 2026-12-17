Fix complete and verified.

## Root cause

`IsolationForest.fit` validates `X` with `_validate_data` (which records `feature_names_in_` and converts a DataFrame to an ndarray), then—when `contamination != "auto"`—called the public `score_samples(X)` to compute `offset_`. `score_samples` re-validates with `reset=False`, sees a plain ndarray while the estimator was fitted with feature names, and emits the spurious warning.

## Changes (`sklearn/ensemble/_iforest.py`)

- Added a private `_score_samples(X)` containing the validation-free scoring logic (`-self._compute_chunked_score_samples(X)`).
- `score_samples` now performs `check_is_fitted` + `_validate_data` and delegates to `_score_samples`, so public feature-name checks are unchanged.
- `fit` calls `_score_samples` directly on the already-validated `X`, avoiding the second validation and the warning.
- Since `fit` validates sparse input as CSC while `Tree.apply` requires CSR, `_score_samples` converts sparse input with `tocsr()` (preserving the previous behavior where `score_samples` did the CSC→CSR conversion).

## Verification

- Exact issue reproduction under `-W error` (warnings as errors): passes with no warning.
- Public behavior preserved: predicting with an ndarray after fitting on a DataFrame still warns; mismatched feature names still raise `ValueError`.
- `offset_` numerically identical to the previous path for dense, CSC, and CSR inputs (including forced chunked scoring).
- `.swe-bench/run-tests`: 21/21 tests in `sklearn/ensemble/tests/test_iforest.py` pass.
- `sklearn/tests/test_common.py -k IsolationForest`: 46 passed (plus the pre-existing expected xfail/xpass), confirming estimator checks still pass.

Only `sklearn/ensemble/_iforest.py` is modified; no test files or unrelated code touched.