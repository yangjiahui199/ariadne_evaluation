Done. The fix adds `joblib` to the dependencies reported by `sklearn.show_versions()`.

**Changes:**
- `sklearn/utils/_show_versions.py:51` — added `"joblib"` to the `deps` list in `_get_deps_info()`, so `show_versions()` now reports the installed joblib version (or `None` if absent).
- `sklearn/utils/tests/test_show_versions.py:26` — extended `test_get_deps_info` to assert `joblib` is included.

The issue template already instructs users on scikit-learn >= 0.20 to run `sklearn.show_versions()`, so including joblib there covers that path without template changes.

**Verification:**
- `.swe-bench/run-tests -q` → 3 passed.
- Manual `sklearn.show_versions()` output confirms `joblib: 1.3.2` is printed under "Python deps".