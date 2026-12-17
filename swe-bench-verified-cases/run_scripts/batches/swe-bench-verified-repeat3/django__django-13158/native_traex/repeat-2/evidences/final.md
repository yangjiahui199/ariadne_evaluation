Done. The fix is a single, focused change in `django/db/models/sql/query.py`.

## Root cause

`QuerySet.none()` calls `Query.set_empty()`, which only appended a `NothingNode` to the outer query's `WHERE`. For combined queries (`union()` / `intersection()` / `difference()`), the compiler's `get_combinator_sql()` builds SQL solely from `query.combined_queries` and ignores the outer `WHERE`, so the empty marker had no effect and all combined rows were returned. That's why `ModelMultipleChoiceField.clean([])` (which returns `self.queryset.none()` for an empty submission) silently selected every object.

## Change (`django/db/models/sql/query.py:1778`)

`Query.set_empty()` now propagates emptiness into the combined subqueries, which `get_combinator_sql()` already filters out, yielding `EmptyResultSet` when none remain:

```python
def set_empty(self):
    self.where.add(NothingNode(), AND)
    if self.combined_queries:
        # Clone the combined queries to avoid mutating the queries of the
        # querysets they were combined from.
        self.combined_queries = tuple(query.clone() for query in self.combined_queries)
        for query in self.combined_queries:
            query.set_empty()
```

The subqueries are cloned first because `Query.clone()` shares `combined_queries` by reference; without that, calling `union_qs.none()` would mutate the operand querysets and silently empty them too.

## Verification

- Reproduced the reported form scenario with a temporary test module (since removed): `ModelMultipleChoiceField(queryset=qs.union(qs2)).clean([])` returns 0 objects; also covered `union`/`intersection`/`difference` `.none()` for `len()`, `count()`, `exists()`, `values_list()`, nested combinators, `[0:0]` slices, and non-mutation of operands — all passed.
- `.swe-bench/run-tests` (target module `queries.test_qs_combinators`): 31 tests, OK.
- Full `queries` suite: 388 tests, OK (13 skipped, 2 expected failures).
- `model_forms` + model choice field tests: OK.

Only `django/db/models/sql/query.py` is modified; no test files were changed.