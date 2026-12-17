Fixed. The change is in `django/db/models/fields/files.py:298`.

**Root cause:** `FileField.__init__` evaluates a callable `storage` and stores the result in `self.storage`, keeping the original callable in `_storage_callable`. `deconstruct()` only emitted `storage` when `self.storage is not default_storage`, so a callable returning `default_storage` was dropped and migrations became non-deterministic.

**Fix:** Also emit `storage` whenever a callable was originally supplied, using `_storage_callable` (the original callable) rather than the evaluated instance.

Verified behavior:
- `FileField(storage=get_storage)` where `get_storage` returns `default_storage` → `kwargs["storage"] is get_storage`
- Explicit `default_storage`, `storage=None`, or omitted → `storage` still omitted (unchanged)
- Non-default storage instances and callables returning other storages → unchanged

Tests: `.swe-bench/run-tests` (148 tests, file_storage) and `model_fields` + `migrations.test_writer` (488 tests) all pass.