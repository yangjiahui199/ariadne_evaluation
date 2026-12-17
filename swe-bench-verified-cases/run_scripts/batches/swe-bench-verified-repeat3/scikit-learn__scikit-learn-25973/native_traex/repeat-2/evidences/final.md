Fixed. Summary:

**Root cause:** `SequentialFeatureSelector._get_best_new_feature_score` calls `cross_val_score(..., cv=self.cv, ...)` once per candidate feature. When `cv` is an iterable of splits (e.g. the generator returned by `LeaveOneGroupOut().split(...)`), the first call consumes it; subsequent calls see an exhausted iterable, produce zero splits, and `_aggregate_score_dicts` raises `IndexError: list index out of range`.

**Fix in `sklearn/feature_selection/_sequential.py`:**
- Resolve `self.cv` once in `fit` via `check_cv(self.cv, y, classifier=is_classifier(cloned_estimator))`. For iterables this wraps them in `_CVIterableWrapper`, which materializes the splits into a list, making them reusable across calls. Integer/`None` and splitter-object inputs behave exactly as before.
- Pass the resolved `cv` through to `_get_best_new_feature_score`, replacing `cv=self.cv` in the `cross_val_score` calls.

**Verification:**
- The issue's reproduction script (generator from `LeaveOneGroupOut().split`) now fits successfully.
- Also verified list-of-splits, `cv=5`, and `cv=KFold(5)` still work.
- `.swe-bench/run-tests` → **72 passed** in `sklearn/feature_selection/tests/test_sequential.py`.