Done. The bug is fixed and verified.

## Root cause

`Query.has_select_fields` inferred "explicitly selected columns" from `annotation_select_mask`. But `QuerySet.alias()` after `annotate()` calls `set_annotation_mask(...)` to exclude the alias from the SELECT, which materializes that mask. `In`/`Exact` lookups then believed the RHS query had user-selected fields and skipped clearing the subquery's SELECT to the primary key, producing `sub-select returns 10 columns - expected 1`.

## Fix (`django/db/models/sql/query.py`)

- Added a `Query.selected` attribute that records the columns actually chosen by `values()`/`values_list()` (the `selected` frozenset already computed in `set_values()`).
- `has_select_fields` now returns `bool(self.select or self.selected)`:
  - `self.selected` covers explicit `values()` selections (including annotation/extra-only selections),
  - `self.select` covers columns added later (e.g. `RelatedIn` adding the related target field),
  - an `alias()`-induced annotation mask no longer counts as an explicit selection.

## Test

Added the issue's regression test `test_annotation_and_alias_filter_in_subquery` to `NonAggregateAnnotationTestCase` in `tests/annotations/tests.py` (that class has the fixture data matching the expected publisher list).

## Verification

- Reproduced the original `OperationalError: sub-select returns 10 columns - expected 1`, then confirmed the subquery now compiles to `... WHERE "annotations_book"."id" IN (SELECT U0."id" FROM "annotations_book" U0 WHERE U0."pages" > 400)`.
- `.swe-bench/run-tests annotations`: 81 tests, OK.
- Related suites (`aggregation`, `lookup`, `queries`, `aggregation_regress`, `expressions`, `expressions_window`, `filtered_relation`, `many_to_one`, `many_to_many`, `foreign_object`, `generic_relations`, `ordering`, `custom_lookups`, `update`, `delete`, `bulk_create`): 1,382 tests, OK.
- Full Django suite on SQLite: 15,994 tests, OK (1,311 skipped, 5 expected failures).