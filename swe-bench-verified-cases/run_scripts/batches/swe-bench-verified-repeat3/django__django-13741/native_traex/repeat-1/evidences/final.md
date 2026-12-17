Done. The fix is implemented and verified.

## Changes

**`django/contrib/auth/forms.py`**
- `ReadOnlyPasswordHashField.__init__()` now sets `kwargs.setdefault("disabled", True)`, so the field is disabled by default while callers can still opt out with `disabled=False`.
- Removed `UserChangeForm.clean_password()` — it's no longer needed because disabled fields always use their initial value, so tampered POST data is ignored.

**Docs**
- `docs/topics/auth/customizing.txt`: removed the now-unnecessary `clean_password()` from the custom user model's `UserChangeForm` example.
- `docs/releases/3.2.txt`: added a backwards-incompatibility note about the field being disabled by default and `clean_password()` being removed.

## Verification

- `.swe-bench/run-tests` → 83 tests pass.
- Full `auth_tests` suite → 570 tests pass (7 skipped).
- Direct checks confirm:
  - `ReadOnlyPasswordHashField().disabled is True`, `required is False`
  - `ReadOnlyPasswordHashField(disabled=False).disabled is False` (override preserved)
  - `UserChangeForm` no longer has `clean_password`
  - A custom `UserChangeForm` subclass without `clean_password` ignores a tampered password and retains the initial hash (`changed_data == []`)