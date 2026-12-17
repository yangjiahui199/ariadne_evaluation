Fixed. Here's a summary:

## Root cause

`SequentialFeatureSelector._get_best_new_feature_score` calls `cross_val_score(cv=self.cv, ...)` once per candidate feature. When `cv` is an iterable (e.g. the generator returned by `LeaveOneGroupOut().split(...)`), `cross_val_score` internally wraps it via `check_cv` → `_CVIterableWrapper`, which does `list(cv)` and therefore **consumes the generator on the first call**. Every later candidate evaluation gets an exhausted generator → zero splits → `IndexError: list index out of range` in `_aggregate_score_dicts`.

## Fix (`sklearn/feature_selection/_sequential.py`)

- Materialize an iterable `cv` exactly once in `fit`:
  ```python
  cv = list(self.cv) if isinstance(self.cv, Iterable) else self.cv
  ```
- Pass that materialized `cv` to `_get_best_new_feature_score` (new parameter) instead of `self.cv`, so all candidate evaluations reuse the same splits.
- `self.cv` itself is left untouched (sklearn parameter convention), and behavior for `cv` as int, `None`, or a CV splitter is unchanged.

## Verification

- Exact code from the issue now runs successfully (`selected: [0 3 6 9 10]`).
- Checked generator, list of splits, `int`, `KFold` instance, `None`, `direction="backward"`, and `n_features_to_select="auto"` with `tol`.
- Full local suite: `72 passed` via `.swe-bench/run-tests`.
- Only `sklearn/feature_selection/_sequential.py` is modified.