Fixed. Summary of the root cause and change:

**Root cause**
`QuerySet.alias()` after `annotate()` calls `Query.add_annotation(..., select=False)`, which materializes `annotation_select_mask` (e.g. `{'book_annotate'}`). `Query.has_select_fields` treated any non-empty annotation mask as an explicit projection, so `In.get_prep_lookup()`/`Exact.get_prep_lookup()` skipped replacing the RHS select clause with `pk`. The subquery therefore kept the default select (all model columns + annotation), producing `sub-select returns 10 columns - expected 1`.

**Fix** — `django/db/models/sql/query.py:266`
```python
@property
def has_select_fields(self):
    # Annotations don't restrict the selected columns unless the query
    # selects values explicitly. alias() materializes the annotation mask
    # even when the default select is still in use.
    return bool(
        self.select
        or (not self.default_cols and self.annotation_select_mask)
        or self.extra_select_mask
    )
```
An annotation mask now only counts as an explicit select projection when the default select has been disabled (i.e. by `values()`/`values_list()`), preserving `.values("annotation")` behavior while making `annotate().alias()` querysets select `pk` in `__in`/`exact` lookups.

**Regression test** — added the reported case to `tests/annotations/tests.py` (`test_annotation_and_alias_filter_in_subquery`).

**Verification**
- New regression test passes (was `OperationalError` before the fix).
- `annotations` suite: 81 tests OK.
- Related suites (`queries`, `lookup`, `aggregation`, `aggregation_regress`, `expressions`, `expressions_case`, `extra_regress`, `basic`, `many_to_one`, `one_to_one`, `foreign_object`, `ordering`, `queryset_pickle`): 1250 tests OK.
- Extra manual checks (temporary scratch tests, since removed) confirmed `exact` lookups, aggregate aliases, `pk__in`, and `.values("annotation")` projections all behave correctly.