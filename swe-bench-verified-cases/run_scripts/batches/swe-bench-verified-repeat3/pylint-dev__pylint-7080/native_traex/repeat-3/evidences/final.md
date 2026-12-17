## Summary

Fixed `--recursive=y` ignoring `ignore-paths`.

### Root cause
`ignore-paths` regexes were matched against raw paths. When linting recursively, `os.walk` yields paths that keep the prefix from the argument (`./src/gen/about.py` for `pylint --recursive=y .`) and, on Windows, mix separators (`src/gen\about.py` for `pylint --recursive=y src/`). Anchored patterns such as the reported `^src/gen/.*$` therefore never matched. Additionally, `_discover_files` applied the ignore lists only to directories, not to the individual files it yielded.

### Changes
- `pylint/lint/expand_modules.py`
  - `_is_ignored_file` now normalizes the element with `os.path.normpath` before matching (removes `./` prefixes and unifies separators on Windows).
  - The package-subfile loop now uses `_is_ignored_file` instead of raw regex matching, so nested package files also benefit from normalization.
- `pylint/lint/pylinter.py`
  - `_discover_files` now skips files matching `ignore` / `ignore-patterns` / `ignore-paths` during recursive discovery instead of relying only on later expansion.

### Verification
- Reproduced the bug before the fix (`pylint --recursive=y --ignore-paths='^src/gen/.*$' .` linted `src/gen/*`), and confirmed after the fix only non-ignored files are linted; `--ignore-paths='^src/gen$'` now skips the whole subtree.
- `.swe-bench/run-tests`: **122 passed, 1 skipped, 1 xfailed**.
- `tests/lint/`, `tests/config/`, `tests/checkers/unittest_design.py`: **154 passed** (only `test_warn_about_old_home` fails, an environment issue with read-only `/root/.pylint.d` that also fails on the unmodified baseline).