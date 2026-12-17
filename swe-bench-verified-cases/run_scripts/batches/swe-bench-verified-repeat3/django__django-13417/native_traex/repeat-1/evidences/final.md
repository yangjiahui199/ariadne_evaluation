Fixed. The change is in `django/db/models/query.py:1218`.

**Root cause:** `SQLCompiler.as_sql()` drops the ORDER BY clause for GROUP BY queries when the ordering comes from `Meta.ordering` (`compiler.py:585-591`, via `self._meta_ordering`). `QuerySet.ordered` only checked `default_ordering` and `Meta.ordering`, so it reported `True` even though the generated SQL had no ORDER BY.

**Fix:** `ordered` now also requires that the query has no GROUP BY when relying on the model's default ordering:

```python
elif (
    self.query.default_ordering and
    self.query.get_meta().ordering and
    # A default ordering doesn't affect GROUP BY queries.
    not self.query.group_by
):
```

Explicit `order_by()` / `extra(order_by=...)` still report `True` regardless of GROUP BY, since those do produce an ORDER BY clause.

**Verification:**
- Full `queries` test module: 286 tests OK.
- `aggregation` + `generic_relations`: 147 tests OK.
- A temporary regression test confirmed `Tag.objects.annotate(Count('note'))` (Tag has `Meta.ordering`) now has `ordered == False` with no ORDER BY in SQL, while `.order_by('num_notes')` remains `ordered == True` with ORDER BY. That temporary test was reverted, leaving only the source fix.