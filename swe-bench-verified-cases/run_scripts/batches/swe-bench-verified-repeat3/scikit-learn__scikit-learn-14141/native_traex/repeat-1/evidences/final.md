Done. `joblib` is now included in `show_versions()` output.

**Changes:**
- `sklearn/utils/_show_versions.py:51` — added `"joblib"` to the dependency list in `_get_deps_info()`.
- `sklearn/utils/tests/test_show_versions.py:26` — added `assert 'joblib' in deps_info` to cover the new dependency.

The issue offered adding joblib either to `show_versions` or to the issue template for sklearn > 0.20. Since `ISSUE_TEMPLATE.md` already directs users to run `sklearn.show_versions()` for >= 0.20, extending `show_versions` covers both paths — the template output now includes joblib automatically.

**Verification:** `.swe-bench/run-tests` → 3 passed. Manual `sklearn.show_versions()` output confirms `joblib: 1.3.2` is reported under Python deps. No unrelated behavior changed.