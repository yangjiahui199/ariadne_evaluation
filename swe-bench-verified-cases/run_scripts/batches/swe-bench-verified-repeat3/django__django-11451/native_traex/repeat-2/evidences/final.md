Done. The fix and verification:

**Source change** (`django/contrib/auth/backends.py:42-43`): `ModelBackend.authenticate()` now returns early when `username` or `password` is `None`, before the `get_by_natural_key()` query and the dummy password hashing. This eliminates the pointless `WHERE username IS NULL` query and the expensive hasher run for credentials meant for another backend.

**Regression tests** (`tests/auth_tests/test_auth_backends.py:254-261`): added `test_authenticate_without_username` and `test_authenticate_without_password`, both asserting `assertNumQueries(0)` and a `None` result.

**Verification**: the targeted `.swe-bench/run-tests` suite passes (56 tests), and the full `auth_tests` suite passes (512 tests, 7 skipped). Existing behavior — including the timing-equalization hasher for nonexistent users and custom `USERNAME_FIELD` handling — is preserved.