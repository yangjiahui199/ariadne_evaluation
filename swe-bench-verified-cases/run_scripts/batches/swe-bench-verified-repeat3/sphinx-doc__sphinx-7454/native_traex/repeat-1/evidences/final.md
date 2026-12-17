Done. The fix is in `sphinx/domains/python.py:71-81`.

## Root cause

In signature mode, type annotations are parsed by `_parse_annotation()`, which created every cross-reference with `reftype='class'`. When intersphinx resolves a `class` role it only searches `py:class`/`py:exception` inventory entries, but the Python documentation lists `None` under `py:data` — so no link was produced. Description mode worked because `PyField`/`PyTypedField` already special-case `None` by switching to the `obj` role.

## Change

`_parse_annotation()`'s `make_xref()` now uses `reftype='obj'` when the annotation text is exactly `None`, matching the existing description-mode behavior; all other annotations keep `reftype='class'`. This applies to both parameter and return annotations, and the existing `builtin_resolver` already suppresses nitpicky warnings for `None` when intersphinx isn't configured.

## Verification

- End-to-end reproducer (with a local fake Python inventory, offline): signature mode now emits `href=".../library/constants.html#None">None</a>` while `int` still links as before; description mode is unchanged; `-nW` nitpicky build succeeds both with and without intersphinx.
- `.swe-bench/run-tests -q`: **28 passed** in `tests/test_domain_py.py`.
- Related suites (`test_ext_autodoc`, `test_ext_autodoc_configs`, `test_ext_intersphinx`, `test_util_inspect`): 63 passed, 1 failure (`test_util_inspect.py::test_signature_annotations`) that I confirmed also fails at the unmodified base commit — it's a pre-existing Python 3.9 incompatibility in `sphinx/util/typing.py`, unrelated to this change.

Only `sphinx/domains/python.py` is modified; tests were left untouched.