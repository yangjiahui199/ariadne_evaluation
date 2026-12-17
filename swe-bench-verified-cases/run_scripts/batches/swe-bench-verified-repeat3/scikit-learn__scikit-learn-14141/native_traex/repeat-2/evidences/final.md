Done. `joblib` is now included in `show_versions`.

**Changes**
- `sklearn/utils/_show_versions.py:51` — added `"joblib"` to the `deps` list in `_get_deps_info()`, so `sklearn.show_versions()` reports the installed joblib version (or `None` if unavailable).
- `sklearn/utils/tests/test_show_versions.py:26` — added an assertion that `joblib` appears in the dependency info.

**Verification**
- Ran `.swe-bench/run-tests -q`: all 3 tests in `sklearn/utils/tests/test_show_versions.py` pass.
- Confirmed live output of `sklearn.show_versions()` now includes `joblib: 1.3.2`.