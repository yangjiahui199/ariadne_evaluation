Done. The fix is complete and verified.

## Change

`django/contrib/admin/options.py` — in `ModelAdmin.changelist_view()`, the `list_editable` bulk-save loop is now wrapped in a transaction:

```python
if formset.is_valid():
    changecount = 0
    with transaction.atomic(using=router.db_for_write(self.model)):
        for form in formset.forms:
            if form.has_changed():
                obj = self.save_form(request, form, change=True)
                self.save_model(request, obj, form, change=True)
                self.save_related(request, form, formsets=[], change=True)
                change_msg = self.construct_change_message(request, form, None)
                self.log_change(request, obj, change_msg)
                changecount += 1
```

This uses the same `transaction.atomic(using=router.db_for_write(self.model))` pattern already used by `changeform_view()` and `delete_view()` in the same file. If any object's save or change-log fails midway, all edits from that POST roll back instead of leaving the database in a partially updated state. `transaction` and `router` were already imported.

## Verification

- Added a temporary regression test that patches `log_change` to fail on the second of two changed rows. Without the fix it failed (`(9.0, 9.0) != (4, 1)`, first row's edit persisted); with the fix it passed (all edits rolled back). The test file was then reverted so the final diff is source-only.
- `.swe-bench/run-tests` (full `admin_changelist` suite): 70 tests, OK (7 skipped).
- `admin_views` suite: 441 tests, OK (36 skipped).

Final working tree contains only the `django/contrib/admin/options.py` modification.