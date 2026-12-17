Fix complete and verified.

## Root cause

In signature mode, return/parameter annotations are rendered by `_parse_annotation()` in `sphinx/domains/python.py`. It created every annotation text as a `pending_xref` with `reftype='class'`. Python documents `None` as a `py:data` object, so a class-role reference can never match it — neither in the local domain nor via intersphinx. Description mode already worked because `PyField`/`PyTypedField.make_xref()` special-case `None` to use the `obj` role (the #7428 fix).

## Change

`sphinx/domains/python.py:73` — `make_xref()` now uses `reftype='obj'` for `None` (which maps to all Python object types, including `data`), and keeps `reftype='class'` for everything else. This covers return annotations (`-> None`) and parameter annotations (`x: None`) in both manually written `py:` directives and autodoc-generated signatures. Also added a CHANGES entry.

## Verification

- Node-level assertions: `_parse_annotation("None")` → `pending_xref` with `refdomain='py'`, `reftype='obj'`, `reftarget='None'`; `"int"` stays `reftype='class'`.
- End-to-end build of the issue's reproducer against a local intersphinx inventory containing `None` as `py:data` and `int` as `py:class`: both now render as external links in signature mode (`html/index.html` has `constants.html#None` and `functions.html#int`), with `-nW` build passing.
- `./.swe-bench/run-tests`: **28 passed**.
- Regression suites (`test_ext_autodoc.py`, `test_ext_autodoc_configs.py`, `test_ext_intersphinx.py`): **61 passed**.

Working tree contains only the source fix and CHANGES entry; no test files were modified.