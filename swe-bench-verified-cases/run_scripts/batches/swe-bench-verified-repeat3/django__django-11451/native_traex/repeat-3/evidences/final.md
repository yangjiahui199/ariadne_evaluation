Fix implemented and verified.

## Change

`django/contrib/auth/backends.py` — `ModelBackend.authenticate()` now short-circuits before touching the database or password hasher when either credential is missing:

```python
def authenticate(self, request, username=None, password=None, **kwargs):
    if username is None:
        username = kwargs.get(UserModel.USERNAME_FIELD)
    if username is None or password is None:
        return
    try:
        user = UserModel._default_manager.get_by_natural_key(username)
    ...
```

This prevents the pointless `WHERE username IS NULL` query and the expensive `UserModel().set_password(password)` timing-mitigation hasher run when credentials are intended for another authentication backend.

## Verification

- Provided suite (`./.swe-bench/run-tests`, i.e. `auth_tests.test_auth_backends`): **54 tests, all pass**.
- Temporary regression checks (since removed) confirmed:
  - `username=None` with or without a password → **0 database queries**
  - `password=None` → **0 database queries**
  - no password hasher invocation when `username` is `None`
- Final working tree contains only the source change; no test files were modified.