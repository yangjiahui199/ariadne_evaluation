# Rule Review — standard indexing protocol (`__index__`) support

- Baseline snapshot: `f941e5db2bb22153ce0536da39a12e837213e5af` (HEAD, "Benchmark baseline")
- Scope reviewed: `src/semver/version.py`, `tests/test_index.py`, `docs/usage/access-parts-through-index.rst`

## Change summary

`Version.__getitem__` previously recognized only plain `int` (via
`isinstance(index, int)`) and `slice`. The change switches the non-slice branch
to the standard indexing protocol using `operator.index(index)`, so any object
implementing `__index__()` is accepted and behaves exactly like the integer it
returns.

## Findings

### `src/semver/version.py`

- `import operator` and `SupportsIndex` are added; both are used (`operator.index`
  at line 638, `SupportsIndex` in the `__getitem__` annotation).
- The old `isinstance(index, int)` branch is replaced with
  `if not isinstance(index, slice): index = operator.index(index); index = slice(index, index + 1)`.
  `operator.index()` is the canonical way to honor the indexing protocol: it
  invokes `__index__()`, requires the result to be an `int`, and raises
  `TypeError` otherwise. It also gives `__index__` precedence over `__int__`,
  matching the required semantics.
- Plain `int` and `bool` behavior is unchanged (both satisfy `__index__`).
- `slice` handling is unchanged: the branch is skipped for slices.
- Negative-index restriction is preserved: `operator.index(-1)` yields
  `slice(-1, 0)`, and the existing negative check raises
  `IndexError("Version index cannot be negative")`.
- Undefined-part behavior is preserved: out-of-range indices produce an empty
  part list and raise `IndexError("Version part undefined")`.
- The removed `index = cast(slice, index)` is now dead (the branch guarantees a
  `slice`); `cast` remains used elsewhere (line 649), so the import is not orphaned.
- The negative check's `and`/`or` precedence (`(a and b) or c`) is unchanged from
  baseline; because `index` is always a `slice` at that point, it reduces to
  `(start < 0) or (stop < 0)` and preserves existing behavior.

### `tests/test_index.py`

- New `IndexLike` (only `__index__`) and `IndexAndIntLike` (`__index__`=1,
  `__int__`=0) fixtures are added.
- Parametrized tests cover: positive index-like access (0–4), `__index__` taking
  precedence over `__int__`, negative index-like errors, and undefined-part
  index-like errors. They match the existing test style and exercise the new
  protocol paths, including the two error branches.

### `docs/usage/access-parts-through-index.rst`

- Adds a documented example of an object implementing `__index__`; content is
  consistent with the implementation.

## Conclusion

- Verdict: **passed** — no defects found; the change is minimal, idiomatic, and
  preserves all documented edge cases (negative index rejection, undefined part,
  slice, `int`, `bool`).
