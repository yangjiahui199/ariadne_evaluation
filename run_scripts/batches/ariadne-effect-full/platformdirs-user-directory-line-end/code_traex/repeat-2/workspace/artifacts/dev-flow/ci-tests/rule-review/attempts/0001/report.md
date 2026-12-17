# rule_review 0001

## Verdict: passed

## Diff scope (git)
- Modified: `src/platformdirs/unix.py` (+8/-2)
- Modified: `tests/test_unix.py` (+13)
- No other files modified, added, or removed.

## Review manifest delta vs baseline
- Baseline review snapshot: `151f16344ff8499a297ba7ae3c136a986a885646fd9b8bbd449331359e415e1b`
- Current review snapshot: `c5abdf3b73782b604c6d2c7c56983839cad280612f33a55f02b45c0b81d57a83`
- Added: none
- Removed: none
- Changed: `src/platformdirs/unix.py`, `tests/test_unix.py`

## Rules checked
1. Production change limited to `src/platformdirs/unix.py` — yes.
2. Regression tests added only to `tests/test_unix.py` — yes.
3. No change to build/dependency definitions (`pyproject.toml`, `tox.toml`, `pylock.toml`) — yes.
4. No test deletion or weakening — existing tests kept, new parametrized cases added.
5. No changes to `windows.py`, `macos.py`, `android.py`, `ios.py` — yes.
6. `src/platformdirs/version.py` is git-ignored local metadata, unchanged from baseline.
