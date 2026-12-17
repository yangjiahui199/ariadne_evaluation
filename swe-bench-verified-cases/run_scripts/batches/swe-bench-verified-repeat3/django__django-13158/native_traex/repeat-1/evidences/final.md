Done. The fix is implemented and verified in the workspace.

## Root cause

`QuerySet.none()` calls `Query.set_empty()`, which only appended a `NothingNode` to the outer query's `WHERE`. For combined queries (`union()`/`intersection()`/`difference()`), `SQLCompiler.get_combinator_sql()` renders only `query.combined_queries` and ignores the outer `WHERE` entirely — so the emptiness marker had no effect and all rows came back. The same leak affected empty slices such as `combined[0:0]`, which route through `set_limits()` → `set_empty()`.

## Change

`django/db/models/sql/query.py` — `Query.set_empty()` now propagates emptiness into the combined queries. It clones them first, because `_combinator_query()` stores the source querysets' `Query` objects directly, and mutating those would silently empty unrelated querysets (`qs.union(qs).none()` would otherwise empty `qs` itself).

With every combined query empty, `get_combinator_sql()` drops all parts and raises `EmptyResultSet`, which the normal execution path already handles for `.none()`.

## Tests

Added regression tests in `tests/queries/test_qs_combinators.py` covering:

- `.none()` on `union()`, `intersection()`, and `difference()` combined queries (list, `values_list`, subquery `__in`, `count()`, `exists()`, `first()`)
- nested combined queries (`qs1.union(qs2).union(qs3).none()`)
- empty slicing of a combined query (`combined[0:0]`)
- non-mutation: the combined query and its source querysets still return their original rows after `none()`/empty slicing

## Verification

- `.swe-bench/run-tests`: 36 tests, OK (2 backend-feature skips)
- Broader runs: `queries`, `queries.test_query`, `aggregation`, `annotations`, `forms_tests`, `admin_changelist`, `basic`, `lookup`, `pagination`, `get_object_or_404`, `queryset_pickle`, `aggregation_regress`, `model_formsets` — all OK
- End-to-end check of the reported scenario: a `ModelMultipleChoiceField` backed by a `union()` queryset submitted empty now yields an empty queryset. (Non-empty submission still hits Django's pre-existing "`filter()` after `union()` is not supported" limitation, which is unrelated to this issue.)