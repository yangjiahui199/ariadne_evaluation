The fix is complete and verified.

## Change

**`sphinx/domains/python.py`** — `PyXrefMixin.make_xrefs` (`sphinx/domains/python.py:307`): added `|` (with optional surrounding whitespace) to the type-target delimiter regex:

```python
delims = r'(\s*[\[\]\(\),](?:\s*or\s)?\s*|\s+or\s+|\s*\|\s*|\.\.\.)'
```

This makes the Python domain split union type specifications into separate cross-references when rendering doc fields such as:

```restructuredtext
:param text: a text
:type text: bytes | str
```

**`CHANGES`** — added a feature entry referencing #9258.

## Why this location

Field-list types (`:type:`, `:vartype:`, `:rtype:`, and embedded `:param int | str name:`) are rendered through `PyXrefMixin.make_xrefs`, which previously split only on brackets, commas, `or`, and `...` — so `bytes | str` became a single unresolved target. `:type:` options on `py:data`/`py:attribute` signatures already went through `_parse_annotation`, which handles `ast.BitOr`, so they were unaffected.

## Verification

- Reproduced the original issue: `bytes | str` rendered as one plain target.
- After the fix, ad-hoc builds produce separate `pending_xref` nodes for `bytes` and `str` (with ` | ` punctuation preserved) for:
  - `:type text: bytes | str`
  - `:rtype: bytes | str`
  - `:param int | str both:`
  - `py:data` / `py:attribute` `:type: int | str`
- Ran the repository's test command: `.swe-bench/run-tests -q` → **45 passed**, including the existing union-operator test and all field-list tests.