Fixed and verified.

## Change

**`django/db/models/fields/files.py:298`** — `FileField.deconstruct()` only compared the *evaluated* storage against `default_storage`. A callable that returns `default_storage` was therefore dropped from the deconstructed kwargs, causing the migration to lose `storage=...` (and flip-flop depending on which storage the callable returned at import time).

The condition now also checks for a stored callable reference:

```python
if self.storage is not default_storage or hasattr(self, "_storage_callable"):
    kwargs["storage"] = getattr(self, "_storage_callable", self.storage)
```

So an explicitly passed callable is always preserved as a reference to the callable, while plain `FileField()` (or `storage=default_storage`) still omits the kwarg as before. `ImageField` inherits the fix.

## Tests

Added two regression tests in `tests/file_storage/tests.py` (`FieldCallableFileStorageTests`):
- `test_deconstruction_callable_returning_default_storage` — callable returning `default_storage` is preserved in deconstructed kwargs.
- `test_deconstruction_default_storage` — plain field still omits `storage`.

## Verification

- `.swe-bench/run-tests` — 150 tests, all pass.
- `model_fields.test_filefield` — 13 tests, all pass.