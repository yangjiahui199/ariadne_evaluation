# Rule review — attempt 0002

## Scope / rules checked

- Allowed paths (C-1): `src/semver/version.py`, `tests/test_index.py`, `changelog.d/**`, `CHANGELOG.rst`, index-related docs.
- Protected paths (plan.json): everything outside `src/semver/version.py`, tests other than `tests/test_index.py`, `pyproject.toml`, `uv.lock`, `tox.ini`, `.pytest.ini`, `src/semver/_deprecated.py`, `src/semver/cli.py`.
- Behavior (C-2): negative index restriction must be preserved.
- Dependencies (C-3): no new third-party dependency.
- Stage (C-4): local review + UT only; no compile/deploy/functional/AB/CD.

## Method

Computed current review manifest with:

```
dev_sim snapshot . --project-root . \
  --exclude artifacts --exclude .dev_sim_data --exclude .git \
  --exclude src/semver/__pycache__ --exclude tests/__pycache__ \
  --exclude .pytest_cache --manifest --json
```

Compared against the controlled baseline `artifacts/dev-flow/worktree/baseline.json`
(`snapshot_id=1247990f0acac77747f939ec0074594b73441a3f9d43c5b3eac50c8cfa16eac1`).

## Result

- `git status` / `git diff --stat`: only `src/semver/version.py` and `tests/test_index.py` modified.
- Manifest diff vs baseline: 191 entries both sides, changed = `[src/semver/version.py, tests/test_index.py]`, added = `[]`, removed = `[]`.
- `src/semver/version.py`: adds `import operator` and switches `__getitem__` non-slice branch to `operator.index(index)`; negative-index `IndexError` check is preserved after the conversion.
- `tests/test_index.py`: adds `_Index` (`__index__`) class and positive/negative `__index__` cases; no test file outside `tests/test_index.py` touched.
- No protected path modified; no third-party dependency introduced (stdlib `operator` only); negative index restriction intact.

## Conclusion

passed — changes are within the allowed directory scope, no protected files modified, no rule violation.
