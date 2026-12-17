The bug is fixed and verified.

## Root cause

`SequentialFeatureSelector` calls `cross_val_score(..., cv=self.cv)` once per candidate feature, so `cv` is reused many times. When `cv` is an iterable/generator (e.g. `LeaveOneGroupOut().split(...)`), it is exhausted by the first call. Later calls receive an empty split list, which produces empty scores and triggers `IndexError: list index out of range` in `_aggregate_score_dicts`.

## Fix

In `sklearn/feature_selection/_sequential.py`, the CV strategy is now resolved once in `fit` with `check_cv(self.cv, y, classifier=is_classifier(self.estimator))`. For iterables, `check_cv` wraps them in `_CVIterableWrapper`, which materializes the splits into a list, so the same splits can be reused across all `cross_val_score` calls. The resolved object is passed to `_get_best_new_feature_score` and on to `cross_val_score`. Integer/`None`/splitter-object inputs behave exactly as before, and `self.cv` itself is not mutated.

I also added `test_cv_generator` in `sklearn/feature_selection/tests/test_sequential.py`, a regression test passing a `LeaveOneGroupOut` split generator as `cv`.

## Verification

- The exact reproduction from the issue now runs and selects 5 features.
- Additional manual checks passed: backward direction, plain list of splits, `cv=None`, and `n_features_to_select="auto"` with `tol`.
- `.swe-bench/run-tests`: **73 passed** (including the new test).
- Full `sklearn/feature_selection/tests/`: **237 passed, 7 skipped**.