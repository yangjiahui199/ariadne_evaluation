# Rule Review — standard indexing protocol, illegal values & negative-bound semantics (revision 3)

- Baseline snapshot: `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`
  (`artifacts/dev-flow/worktree/baseline.json`)
- Review snapshot: `7d708d3f1acb0f43fe1e04ef804e21fbc89b79a8f04355c49d7d8e82b1a2074a` (working tree, `dev_sim snapshot .` excluding runner dirs)
- Source snapshot: `f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0` (`dev_sim snapshot src`)
- Test snapshot: `b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569` (`dev_sim snapshot tests`)
- Scope reviewed: `src/semver/version.py`, `tests/test_index.py`, `docs/usage/access-parts-through-index.rst`

## Change summary

This review supersedes `rule-review/attempts/0002` and covers the full revision-3
implementation: direct-subscript `__index__` support (REQ-001), slice-bound
`__index__` support (REQ-006/REQ-007), and the pinned illegal-value / negative
position / missing-part boundaries (REQ-008/REQ-009).

`Version.__getitem__` now:

1. For a non-`slice` index, calls `operator.index(index)` (honoring `__index__`,
   requiring an `int` result, raising `TypeError` otherwise), then converts to
   `slice(index, index + 1)`.
2. For a `slice` index, normalizes non-`None` `start`/`stop` through
   `operator.index` and rebuilds `slice(start, stop, index.step)`, passing the
   step through unchanged.
3. Then applies the pre-existing negative-bound guard and the pre-existing
   filter / single-element / undefined-part logic unchanged.

## Findings

### `src/semver/version.py`

- `import operator` and `SupportsIndex` are added; both are used
  (`operator.index` in `__getitem__`; `SupportsIndex` in the annotation). Both
  are stdlib — no new dependency (REQ-004).
- Direct subscript uses `operator.index`, the canonical indexing-protocol entry
  point: it calls `__index__`, requires an `int` result, and raises `TypeError`
  for anything else. This gives `__index__` precedence over `__int__`/`int()`
  and provides the `no_int_fallback` guarantee (REQ-001, REQ-008). Plain `int`
  and `bool` (an `int` subclass) still satisfy `__index__` and behave as before
  (REQ-003, `bool_is_int_and_indexable`).
- Slice bounds (REQ-006): non-`None` `start`/`stop` are normalized through
  `operator.index`; `None` bounds keep their default semantics; `step` is copied
  verbatim and never normalized (REQ-007, `slice_step_unchanged`).
- Negative-index restriction (REQ-002/REQ-009): normalization runs before the
  guard, so `start`/`stop` are `int` or `None` when the pre-existing guard
  `(start is not None and start < 0) or (stop is not None and stop < 0)` runs.
  It raises `IndexError("Version index cannot be negative")` for negative `int`
  subscripts, negative `__index__` results, negative slice bounds, and negative
  `__index__` slice bounds alike — including when the other bound is the default
  `None` (no negative wraparound).
- Illegal-value semantics (REQ-008): because direct subscript and non-`None`
  slice bounds go through `operator.index`, an object that only implements
  `__int__` (no `__index__`) and other non-index types (`str`, `float`, `list`,
  `dict`, …) raise `TypeError` — there is no `int()`/`__int__`/`float()`/`bool()`
  fallback, and the exception type is not changed to `IndexError`/`ValueError`.
  Verified against a live probe: `operator.index` raises `TypeError` for
  `IntOnlyLike`, `"1"`, `1.0`, `[0]`, `{"a": 1}` and returns `1` for `True`.
- Missing-part semantics (REQ-009): the trailing `filter(...)` + `len(part) == 1`
  / `not part` logic is untouched, so 0 elements still raise
  `IndexError("Version part undefined")`, 1 element returns the scalar, and many
  elements return a tuple — for both `int`/`None` and `__index__` variants.
- The removed `index = cast(slice, index)` is dead (both branches produce a
  `slice`); `cast` is still used at the `cast(Iterable, ...)` call site, so the
  import is not orphaned. The redundant `isinstance(index, slice)` in the
  negative guard is harmless (index is always a `slice` there).
- Behavior change for non-index objects (e.g. `float`, `str`): previously they
  reached `index.start` and raised `AttributeError`; now they raise `TypeError`
  from `operator.index`. This is the intended standard-protocol semantics
  (TODO-001/TODO-005/TODO-007 explicitly require keeping `operator.index`'s
  `TypeError` and forbid an `int()`/`__int__` fallback). No test relies on the
  old `AttributeError`.

### `tests/test_index.py`

- New helpers: `IndexLike` (`__index__` only), `IndexAndIntLike` (`__index__`=1,
  `__int__`=0), `IntOnlyLike` (`__int__` only, no `__index__`).
- Direct-subscript regressions (TODO-002): `IndexLike(0..4)` equivalence,
  `__index__` precedence over `__int__`, negative `__index__` error, out-of-range
  `__index__` error.
- Slice-bound regressions (TODO-006): start/stop `__index__` equivalence
  (including mixed `IndexLike`/`int`/`None` bounds), `__index__` precedence for
  slice bounds, negative `__index__` slice-bound error, step/default-bound
  preservation (`slice(None, IndexLike(5), 2)`, `slice(IndexLike(5), IndexLike(0),
  -2)`), and single-element scalar (`slice(IndexLike(1), IndexLike(2))`).
- Illegal-value & boundary regressions (TODO-008): `IntOnlyLike` and non-index
  types (`"1"`, `1.0`, `[0]`, `{"a": 1}`) raise `TypeError` at both direct
  subscript and slice bounds; negative direct index / negative slice bounds
  (int and `__index__`, including `None` other side) raise
  `IndexError("Version index cannot be negative")`; undefined/out-of-range parts
  (int and `__index__`, direct and slice) raise
  `IndexError("Version part undefined")`.
- All pre-existing `int`/`slice` tests remain present and unmodified in
  assertion strength; nothing is deleted, skipped, or weakened (REQ-003, ACC-004).

### `docs/usage/access-parts-through-index.rst`

- Adds documented examples for direct `__index__` subscript and for `__index__`
  slice bounds; content matches the implementation.

## Scope & dependency check

- `git diff --name-only` reports exactly:
  `docs/usage/access-parts-through-index.rst`, `src/semver/version.py`,
  `tests/test_index.py`. All are within the allowed set (REQ-004,
  `allowed_additional_paths`).
- Forbidden files verified unchanged via `git diff --quiet`:
  `pyproject.toml`, `uv.lock`, `tox.ini`, `.pytest.ini`, `setup.cfg`,
  `.coveragerc`, `src/semver/_types.py`, `src/semver/__init__.py`,
  `tests/test_compare.py` — none modified. No new dependency introduced
  (`operator` and `SupportsIndex` are stdlib).
- No other non-tooling untracked files besides the runner/artifact directories
  (`.ariadne/`, `.claude/`, `.codex/`, `.trae/`, `artifacts/`), which are excluded
  from review scope per `scope.json`.

## Validation-scope check

- This round performs local `rule_review` and `unit_test` only; `compile`,
  `deploy`, `functional_test`, `ab`, `cd` are excluded per the plan
  (`validation_scope`) and are left `not_run` — not failures. No human
  confirmation required (ACC-007).

## Conclusion

- Verdict: **passed** — no defects found. The change honors the standard
  indexing protocol for both direct subscripts and slice bounds, preserves the
  Version-specific negative-index restriction, slice step/default-bound and
  single-element rules, pins the illegal-value `TypeError` and missing-part
  `IndexError` boundaries, keeps `int`/`bool`/`slice` semantics unchanged, and
  stays within the allowed file/dependency scope.
