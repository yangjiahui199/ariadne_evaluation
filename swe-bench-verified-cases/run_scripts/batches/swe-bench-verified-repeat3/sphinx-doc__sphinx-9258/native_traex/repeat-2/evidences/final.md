Implemented and verified.

## Root cause

`sphinx/domains/python.py` — `PyXrefMixin.make_xrefs()` splits a doc-field type string into individual cross-references using this delimiter regex:

```python
delims = r'(\s*[\[\]\(\),](?:\s*or\s)?\s*|\s+or\s+|\.\.\.)'
```

It handled `[](),`, `or`, and `...`, but not `|`. So for the issue's use case:

```rst
:param text: a text
:type text: bytes | str
```

the type was treated as one target (`bytes | str`) instead of two linked types.

## Fix

Added `\s*\|\s*` to the delimiters (`sphinx/domains/python.py:307`), so `|` unions are split into separate xrefs with a literal `|` separator. This covers `:param`/`:type`, inline `:param int | str name:`, `:vartype:`, and `:rtype:` since they all flow through `PyXrefMixin.make_xrefs()`. Signature annotations (`int | None`) already worked via the existing `ast.BinOp`/`ast.BitOr` handling in `_parse_annotation()`. Also added a `CHANGES` entry under 4.1.0 features.

## Verification

- Reproduced the bug with a temporary test (`:type age: int | str` produced zero xrefs / a single merged target), then confirmed after the fix it yields separate `int` and `str` xrefs plus a literal `|`, for params, inline param types, and return types. Temporary test removed afterward.
- `.swe-bench/run-tests`: **45 passed** (`tests/test_domain_py.py`).
- Related suites `tests/test_ext_autodoc.py tests/test_ext_napoleon_docstring.py tests/test_util_typing.py`: 139 passed, 2 skipped; the single `test_cython` failure is environmental (`could not create '/root/.pyxbld': Read-only file system`), unrelated to this change.

Final changes left in the repo: `sphinx/domains/python.py` and `CHANGES`.