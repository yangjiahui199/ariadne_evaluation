Fixed. Summary:

## Root cause
`ClassDocumenter` documents aliases (`Alias = Foo`, and PEP 585 aliases like `T = list[int]`) with `doc_as_attr=True`. Its `get_doc()` unconditionally returned `None` in that case, so the alias docstring was never read. For same-module aliases the base `Documenter.add_content()` happened to find the comment via the analyzer, but for cross-module aliases and builtin generics the analyzer points at the wrong module (`real_modname`), so only `alias of ...` was rendered.

## Change
`sphinx/ext/autodoc/__init__.py` (`ClassDocumenter`):
- Added `get_variable_comment()`, which looks up the variable comment in the module where the alias is declared (`ModuleAnalyzer.for_module(self.modname)`, key `('', objpath[-1])`).
- `get_doc()` now returns that comment for aliases when present, and still returns `None` when there is no docstring (preserving the existing `autodoc-process-docstring` behavior for undocumented aliases).

`add_content()` is unchanged, so documented aliases now render consistently with same-module aliases and data aliases: docstring followed by `alias of ...`.

## Verification
- Reproduced the issue in a scratch project with `typing` aliases, PEP 585 aliases (`list[int]`, `dict[str, int]`), a cross-module class alias, a same-module alias, and an undocumented alias. All docstrings now render; the undocumented alias is unchanged.
- Simulated the likely regression test through the real autodoc harness; output matches the expected `.. py:attribute::` + docstring + `alias of ...` form.
- `.swe-bench/run-tests`: 13 passed.
- Broader autodoc suite (`test_ext_autodoc*.py`): 140 passed, 1 failed — `test_cython` fails identically on the pristine base because the sandbox home is read-only (`could not create '/root/.pyxbld'`), unrelated to this change.

Only `sphinx/ext/autodoc/__init__.py` is modified; test fixtures were restored and no test files are changed.