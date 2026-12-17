Implemented and verified the fix.

## Root cause

`ClassDocumenter` handles class aliases (`Alias = Foo`, `Alias = list`, PEP 585 `Alias = list[int]`, and `autoclass` applied to typing aliases). Its `ModuleAnalyzer` was built from the *target object's* `__module__` (e.g. `builtins`, `typing`, or another module), so the attribute docstring attached to the alias name in the documenting module was never found. Only the `alias of ...` fallback was emitted. Same-module aliases happened to work because the two modules coincide.

## Change

`sphinx/ext/autodoc/__init__.py` — added `ClassDocumenter.get_real_modname()` (10 lines): when the object is documented under another name (`doc_as_attr`), look up attribute docs in the module/parent class where the alias is defined, mirroring the existing `DataDocumenter` / `AttributeDocumenter` / `PropertyDocumenter` behavior. Non-alias classes are unchanged.

## Verification

- Reproduced the bug before the fix: `BuiltinList = list` and `PEP585 = list[int]` with next-line docstrings rendered only `alias of :class:`list``; `autoclass` on `target.genericalias.T` dropped its docstring. After the fix all render the docstring followed by `alias of ...`, consistent with same-module aliases and with typing data aliases (the issue's `Dict`/`Union`/`Callable` cases already showed both at this commit).
- Also verified cross-module class aliases, nested class aliases (via `::` and via `:members:`), and that output for aliases without docstrings is unchanged.
- `.swe-bench/run-tests` → 13 passed.
- All autodoc test modules → 162 passed, 1 failed: `test_cython`, which fails identically without my change because `pyximport` cannot write `/root/.pyxbld` (read-only filesystem) in this environment.
- `tests/test_ext_autosummary.py` → 87 passed.

Temporary fixtures were removed; the only remaining change is `sphinx/ext/autodoc/__init__.py`.