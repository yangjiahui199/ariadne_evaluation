Implemented the fix.

## Changes

**`django/contrib/auth/forms.py`**
- `ReadOnlyPasswordHashField.__init__()` now sets `kwargs.setdefault('disabled', True)`, so the field is disabled by default while still allowing an explicit `disabled=False`.
- Removed the now-redundant `bound_data()` and `has_changed()` overrides — `forms.Field` already returns the initial value for bound data and reports no change when `disabled=True`.
- Removed `UserChangeForm.clean_password()`, since the disabled field preserves the initial password hash even if a user tampers with submitted data.

**Docs**
- `docs/topics/auth/customizing.txt`: removed the `clean_password()` method from the full custom-user example.
- `docs/releases/3.2.txt`: added a miscellaneous note about the new default.

## Verification

- `.swe-bench/run-tests` (targeted `auth_tests.test_forms`): **83 tests OK**
- Full `auth_tests`: **570 tests OK** (7 skipped)
- `admin_views` + `admin_widgets`: **464 tests OK** (37 skipped)
- `forms_tests`: **693 tests OK** (1 skipped)
- Manual check confirmed a custom `ModelForm` using `ReadOnlyPasswordHashField()` without `clean_password` ignores a tampered submitted password and cleans to the stored hash; `disabled=False` still opts out. The temporary test file was removed.