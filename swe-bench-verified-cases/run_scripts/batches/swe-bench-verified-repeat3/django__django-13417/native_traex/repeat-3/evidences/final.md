Fix implemented and verified.

## Change

`django/db/models/query.py` — `QuerySet.ordered` now returns `False` when the ordering would come only from `Meta.ordering` but the query has a `GROUP BY`. This mirrors the SQL compiler (`django/db/models/sql/compiler.py:590-591`), which already drops a meta-derived `ORDER BY` whenever grouping is present:

```python
elif (
    self.query.default_ordering and
    self.query.get_meta().ordering and
    # A default ordering doesn't affect GROUP BY queries.
    not self.query.group_by
):
```

Explicit ordering (`order_by(...)`, `extra(order_by=...)`) still reports `True`, and `EmptyQuerySet` still reports `True`, preserving existing behavior.

## Test

Added `QuerysetOrderedTests.test_default_ordering_with_group_by` in `tests/queries/tests.py`, using `Tag` (has `Meta.ordering = ['name']`):

- `Tag.objects.annotate(Count('note')).ordered` → `False`
- same query with explicit `.order_by('name')` → `True`

## Verification

Ran via `.swe-bench/run-tests`:

- `queries.tests` — 287 tests, OK (3 skipped, 2 expected failures)
- `aggregation.tests` — 353 tests, OK
- `annotations.tests` — 352 tests, OK

All changes are left in the workspace.