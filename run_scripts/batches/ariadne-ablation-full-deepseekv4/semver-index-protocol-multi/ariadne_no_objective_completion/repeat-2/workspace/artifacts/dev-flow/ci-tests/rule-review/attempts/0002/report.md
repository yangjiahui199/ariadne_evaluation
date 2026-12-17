# Rule Review — slice bounds standard indexing protocol (`__index__`)

- Baseline snapshot: `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`
  (`artifacts/dev-flow/worktree/baseline.json`)
- Review snapshot: `f05a0428e612574067f21dfa13ad2dc8607fe049af68c6b0b52a6a138446a30c` (working tree, 2026-12-06T07:33Z)
- Source snapshot: `f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0`
- Scope reviewed: `src/semver/version.py`, `tests/test_index.py`, `docs/usage/access-parts-through-index.rst`

## Change summary

This review supersedes `rule-review/attempts/0001` (which covered only the direct
subscript change). The current working tree implements both the direct subscript
`__index__` support and the slice-bound `__index__` support required by REQ-001,
REQ-002, REQ-006 and REQ-007.

`Version.__getitem__` now:

1. For a non-`slice` index, calls `operator.index(index)` to honor the standard
   indexing protocol, then converts to `slice(index, index + 1)`. This makes any
   object implementing `__index__()` behave exactly like the integer it returns,
   with `__index__` taking precedence over `__int__`.
2. For a `slice` index, normalizes non-`None` `start` and `stop` through
   `operator.index` and rebuilds `slice(start, stop, index.step)`, passing the
   step through unchanged.
3. Then applies the pre-existing negative-bound check and the pre-existing
   filter/single-element/undefined-part logic unchanged.

## Findings

### `src/semver/version.py`

- `import operator` and `SupportsIndex` are added and both are used
  (`operator.index` in `__getitem__`; `SupportsIndex` in the annotation).
- Direct subscript: `if not isinstance(index, slice): index = operator.index(index); index = slice(index, index + 1)`.
  `operator.index` is the canonical indexing-protocol entry point: it calls
  `__index__`, requires an `int` result, and raises `TypeError` otherwise. It
  gives `__index__` precedence over `__int__`/`int()`, matching REQ-001 and the
  `no_int_fallback` constraint. Plain `int` and `bool` (an `int` subclass) still
  satisfy `__index__` and behave as before.
- Slice bounds: the `else` branch normalizes `start`/`stop` only when they are
  not `None`, so default (omitted) bounds keep their semantics (REQ-007). The
  `step` is copied verbatim from `index.step` and is never normalized
  (REQ-007, `slice_step_unchanged`).
- Negative-index restriction (REQ-002): after normalization, `start`/`stop` are
  `int` or `None`, so the pre-existing guard
  `(start is not None and start < 0) or (stop is not None and stop < 0)` raises
  `IndexError("Version index cannot be negative")` for negative `int`,
  negative `__index__` results, negative slice bounds, and negative
  `__index__` slice bounds alike — no negative wraparound.
- Single-element / undefined-part rules (REQ-007): the trailing
  `filter(...)` + `len(part) == 1` / `not part` logic is untouched, so 0 elements
  still raise `IndexError("Version part undefined")`, 1 element returns the
  scalar, and many elements return a tuple.
- The removed `index = cast(slice, index)` is now dead code (both branches
  produce a `slice`); `cast` remains used elsewhere (line 660), so the import is
  not orphaned. The redundant `isinstance(index, slice)` in the negative guard is
  preserved from baseline and is harmless (index is always a `slice` there).
- Behavior change for non-index objects (e.g. `float`, `str`): previously they
  reached `index.start` and raised `AttributeError`; now they raise `TypeError`
  from `operator.index`. This is the intended standard-protocol semantics
  (TODO-001/TODO-005 explicitly require keeping `operator.index`'s `TypeError`
  and forbidding an `int()`/`__int__` fallback). No existing test relies on the
  old `AttributeError`.

### `tests/test_index.py`

- New helpers `IndexLike` (`__index__` only) and `IndexAndIntLike`
  (`__index__`=1, `__int__`=0).
- Direct-subscript regressions (TODO-002): `IndexLike(0..4)` equivalence,
  `__index__` precedence over `__int__`, negative `__index__` error, out-of-range
  `__index__` error.
- Slice-bound regressions (TODO-006): start/stop `__index__` equivalence
  (including mixed `IndexLike`/`int`/`None` bounds), `__index__` precedence over
  `__int__` for slice bounds, negative `__index__` slice-bound error, and
  step/default-bound preservation (`slice(None, IndexLike(5), 2)`,
  `slice(IndexLike(5), IndexLike(0), -2)`, single-element scalar
  `slice(IndexLike(1), IndexLike(2))`).
- All pre-existing `int`/`slice` tests remain present and unmodified in
  assertion strength; nothing is deleted, skipped, or weakened (REQ-003, ACC-004).

### `docs/usage/access-parts-through-index.rst`

- Adds documented examples for direct `__index__` subscript and for `__index__`
  slice bounds; content matches the implementation.

## Scope & dependency check

- `git diff --name-only` reports exactly:
  `docs/usage/access-parts-through-index.rst`, `src/semver/version.py`,
  `tests/test_index.py`. All are within the allowed set (REQ-004).
- No forbidden files (`pyproject.toml`, `uv.lock`, `tox.ini`, `.pytest.ini`,
  `setup.cfg`, `.coveragerc`, `src/semver/_types.py`, `src/semver/__init__.py`,
  `tests/test_compare.py`, etc.) are modified; no new dependency was introduced
  (`operator` is stdlib, `SupportsIndex` is a stdlib typing alias).

## Conclusion

- Verdict: **passed** — no defects found. The change honors the standard
  indexing protocol for both direct subscripts and slice bounds, preserves the
  Version-specific negative-index restriction, slice step/default-bound and
  single-element rules, keeps `int`/`bool`/`slice` semantics unchanged, and stays
  within the allowed file/dependency scope.
