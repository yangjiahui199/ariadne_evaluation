# Rule Review — Version.__getitem__ user-visible docs update (revision 5)

- Baseline snapshot: `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`
  (`artifacts/dev-flow/worktree/baseline.json`)
- Review snapshot: `71f13569c14405fcaba5b70c0f45918045f8fd49cf9b811fe06cb7ace6811e83`
  (working tree, `dev_sim snapshot .` excluding runner dirs, `--manifest`)
- Source snapshot: `2ae29630748f8b8545e7b22637cfc51e9b55a9c0031f3e37e738f1e6b094fd7d`
  (`dev_sim snapshot src`)
- Test snapshot: `b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569`
  (`dev_sim snapshot tests`)
- Snapshot generated at: `2026-12-06T09:23:51Z`
- Scope reviewed: `src/semver/version.py`, `tests/test_index.py`,
  `docs/usage/access-parts-through-index.rst`

## Change summary

This review supersedes `rule-review/attempts/0003` and covers the full
cumulative diff against the original baseline, with this round's delta being the
revision-5 user-visible documentation update (REQ-011, TODO-009). The
implementation itself (direct-subscript `__index__` support REQ-001, slice-bound
`__index__` support REQ-006/REQ-007, and the pinned illegal-value / negative /
missing-part boundaries REQ-008/REQ-009) was already reviewed and passed in
attempt 0003 and is unchanged in behavior.

This round only updates `Version.__getitem__`'s docstring. It adds three
documented behaviors with executable doctest examples, and touches no runtime
logic, no tests, and no dependencies:

1. Objects implementing the standard indexing protocol (`object.__index__`) are
   equivalent to the integer they return (`ver[Index()]` → `4`).
2. Slice start/stop bounds may be such objects, with step / default bounds /
   single-element return rules preserved (`ver[slice(Index(), 3)]` → `(4, 5)`,
   `ver[slice(Index(), 2)]` → `4`).
3. Negative positions are still rejected with
   `IndexError("Version index cannot be negative")` (`ver[NegativeIndex()]`).

The docstring examples were behaviorally verified against the live
implementation: `ver[Index()] == ver[1] == 4`, `ver[slice(Index(), 3)] == (4, 5)`,
`ver[slice(Index(), 2)] == 4`, and `ver[NegativeIndex()]` raises
`IndexError: Version index cannot be negative`. The
`docs/usage/access-parts-through-index.rst` examples likewise match
(`ver[Index(1)] == 3`, `ver[slice(Index(0), Index(3))] == (10, 3, 2)`).

## Findings

### `src/semver/version.py` (docstring only this round)

- The `__getitem__` body is byte-for-byte the same logic reviewed in attempt 0003:
  non-`slice` index → `operator.index(index)` then `slice(index, index + 1)`;
  `slice` index → non-`None` start/stop normalized through `operator.index` and
  rebuilt as `slice(start, stop, index.step)` with the step passed through
  unchanged; then the pre-existing negative-bound guard and the pre-existing
  filter / single-element / undefined-part logic.
- The docstring text matches the implemented semantics exactly:
  - `:param index:` documents positive integer / `__index__` object / `slice`.
  - `:raises IndexError:` documents negative / out-of-range / undefined part.
  - `:raises TypeError:` documents non-integer / non-slice / non-`__index__`.
  - All six doctest examples were verified to produce the documented values or
    exception (see Change summary). No example contradicts the operator.index
    normalization, the negative-index restriction, the missing-part rejection,
    or the TypeError boundary.
- No runtime behavior, signature, annotation, or import changed this round.
  `operator` and `SupportsIndex` are stdlib and were added in earlier revisions.

### `tests/test_index.py`

- Unchanged this round (the three required regression scenarios from REQ-010 —
  custom `__index__` direct subscript, `__index__` slice bounds with step/default
  bounds/single-element rules, and `__int__`-only `TypeError` input — remain in
  place with no `skip`/`xfail`/conditional guards). Nothing was deleted, skipped,
  or weakened.

### `docs/usage/access-parts-through-index.rst`

- Adds documented examples for direct `__index__` subscript and `__index__`
  slice bounds; both verified to match implementation behavior.

## Scope & dependency check

- `git diff --name-only` reports exactly:
  `docs/usage/access-parts-through-index.rst`, `src/semver/version.py`,
  `tests/test_index.py`. All are within the allowed set (REQ-004,
  `allowed_additional_paths`: `docs/usage/access-parts-through-index.rst`).
- Forbidden files verified unchanged via `git diff --quiet`:
  `pyproject.toml`, `uv.lock`, `tox.ini`, `.pytest.ini`, `setup.cfg`,
  `.coveragerc`, `src/semver/_types.py`, `src/semver/__init__.py`,
  `src/semver/_deprecated.py`, `src/semver/cli.py`, `tests/test_compare.py` —
  none modified. No new dependency introduced.
- Untracked entries are only the runner/artifact directories (`.ariadne/`,
  `.claude/`, `.codex/`, `.trae/`, `artifacts/`), which are excluded from review
  scope per `artifacts/dev-flow/worktree/scope.json`.

## Preserved semantics (verified against the live implementation)

- Negative-index restriction (REQ-002/REQ-009): negative direct `int`/`__index__`
  subscripts and negative slice bounds (including `__index__` bounds and a
  default `None` other side) raise `IndexError("Version index cannot be negative")`;
  no Python negative wraparound.
- Illegal-value TypeError (REQ-008): `__int__`-only objects and other non-index
  types (`str`, `float`, `list`, `dict`) raise `TypeError` via `operator.index`
  at both direct subscript and slice bounds; no `int()`/`__int__` fallback.
- Missing-part rejection (REQ-009): out-of-range/undefined parts raise
  `IndexError("Version part undefined")` for direct and slice, `int` and
  `__index__` variants.
- Slice step / default bounds / single-element rules (REQ-007): step passed
  through verbatim, `None` bounds keep default semantics, 0 elements →
  `IndexError`, 1 element → scalar, many → tuple.

## Validation-scope check

- This round performs local `rule_review` and `unit_test` only; `compile`,
  `deploy`, `functional_test`, `ab`, `cd` are excluded per the plan
  (`validation_scope`) and are left `not_run` — not failures. No human
  confirmation required (ACC-007).

## Conclusion

- Verdict: **passed** — no defects found. The docs-only change accurately
  documents the `__index__` direct-subscript equivalence, the `__index__`
  slice-bound support, and the negative-position rejection, matches the
  implemented behavior, stays within the allowed file/dependency scope, and
  changes no runtime behavior, tests, or dependencies.
