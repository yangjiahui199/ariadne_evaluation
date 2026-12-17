Implemented and verified the fix.

## Changes

**`django/contrib/auth/forms.py`**
- `ReadOnlyPasswordHashField.__init__()` now defaults `disabled=True` via `kwargs.setdefault("disabled", True)`, so submitted values are ignored in favor of initial data by the form-cleaning machinery. Callers can still opt out with `disabled=False`.
- Removed `UserChangeForm.clean_password()`, which is now unnecessary because the disabled field handles ignoring tampered POST data.

**Docs**
- `docs/topics/auth/customizing.txt`: removed the now-unneeded `clean_password()` from the full custom-user example.
- `docs/releases/3.2.txt`: noted that `ReadOnlyPasswordHashField` is now disabled by default.

## Verification

- Provided runner (`.swe-bench/run-tests`): **83 tests OK**
- Full `auth_tests` suite: **570 tests OK** (7 skipped)
- Behavior checks:
  - `ReadOnlyPasswordHashField().disabled` → `True`, `required` → `False`
  - Explicit `ReadOnlyPasswordHashField(disabled=False).disabled` → `False`
  - `UserChangeForm` no longer defines `clean_password`, and its password field is disabled
  - Rendered password widget includes the `disabled` attribute
  - Existing regression test `test_bug_19133` (tampered password ignored) still passes

The working tree contains only these changes, left in place in the repository.