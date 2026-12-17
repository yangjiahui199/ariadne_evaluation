Implemented the fix in `django/contrib/auth/backends.py:39`.

**Change:** After resolving `username` from `kwargs` via `USERNAME_FIELD`, `ModelBackend.authenticate()` now returns `None` immediately when either `username` or `password` is `None`:

```python
def authenticate(self, request, username=None, password=None, **kwargs):
    if username is None:
        username = kwargs.get(UserModel.USERNAME_FIELD)
    if username is None or password is None:
        return
    try:
        ...
```

This avoids the useless `WHERE username IS NULL` query and the expensive `set_password()` hasher call when credentials are meant for another backend, while preserving the timing-mitigation behavior for nonexistent users with complete credentials.

**Verification:**
- Ran `.swe-bench/run-tests` (`auth_tests.test_auth_backends`): 54 tests, all pass.
- Additionally verified with temporary tests (since removed) using `CaptureQueriesContext`: `authenticate(username=None, password=None)`, `authenticate(password='test')`, and `authenticate(username='test', password=None)` all execute **0 queries** and return `None`.