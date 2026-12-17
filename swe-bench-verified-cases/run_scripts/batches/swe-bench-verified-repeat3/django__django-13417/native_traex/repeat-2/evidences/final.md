The fix is complete and verified.

## Change

`django/db/models/query.py` — `QuerySet.ordered` now accounts for GROUP BY queries:

```python
elif (
    self.query.default_ordering and
    self.query.get_meta().ordering and
    # A default ordering doesn't affect GROUP BY queries.
    not self.query.group_by
):
```

**Rationale:** `SQLCompiler.as_sql()` already drops the `ORDER BY` clause for grouped queries whose ordering comes from `Meta.ordering` (`compiler.py:588-591`, via `_meta_ordering`). The `ordered` property previously ignored this, so it reported `True` for e.g. `Foo.objects.annotate(Count('pk'))` even though the generated SQL has no `ORDER BY`.

The check uses truthiness of `query.group_by` (not `is None`) to match the compiler: `group_by` can be `True` (expanded at compile time) or a tuple of expressions, and an empty/absent group-by means the default ordering is still emitted. Explicit orderings (`order_by`/`extra(order_by=...)`) remain reported as ordered since they are preserved through GROUP BY queries.

## Verification

- Added a temporary regression test (`Tag.objects.annotate(num_notes=Count('note')).ordered` → `False`, and `.order_by('name').ordered` → `True`); it passed, then I reverted the test file so only the source fix remains.
- Ran the `queries` suite: 286 tests OK.
- Ran `queries`, `aggregation`, `ordering`, and `annotations` together: 443 tests OK (6 skipped, 2 expected failures).

Final diff touches only `django/db/models/query.py`.