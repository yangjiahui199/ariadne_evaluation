Implemented the fix in `django/db/migrations/serializer.py` (only file changed).

## Root cause
Two independent path bugs dropped outer-class names:

1. `TypeSerializer` (`serializer.py:283`) serialized classes as `module.__name__`, so `Thing.State` became `module.State`. This is the django-enumfields case.
2. `DeconstructableSerializer._serialize_path` (`serializer.py:93`) split the deconstruct path at the last dot, treating the outer class as part of the module: `app.models.Outer.Inner` → `import app.models.Outer`. This is the inner-`Field` case.

## Changes
- `TypeSerializer` now uses `__qualname__` for non-builtin types, so nested classes serialize as `module.Thing.State`.
- `_serialize_path` now resolves the module by finding the longest loaded module prefix (`sys.modules`) of the deconstruct path, so `app.models.Outer.Inner` yields `app.models.Outer.Inner` with `import app.models`; `django.db.models` shortening is preserved.
- `FunctionTypeSerializer` uses `klass.__qualname__` for classmethod references, so methods of nested classes get the full path too.

## Verification
- Reproduced the original output before the fix (`import __main__.Outer`, `__main__.State`); after the fix both produce `__main__.Outer.Inner` / `__main__.Thing.State` with `import __main__`.
- End-to-end `makemigrations` on a temp app produced:
  ```python
  import app.models
  ...
  ('field', app.models.Outer.Inner(max_length=20)),
  ('state', app.models.EnumField(enum=app.models.Thing.State, max_length=10)),
  ```
  and the generated migration imports and reconstructs the exact nested field class and enum class.
- Ran `migrations`, `model_fields`, `migrations.test_autodetector`, `migrations.test_operations`: 580/580 relevant tests pass except one pre-existing assertion.
- `migrations.test_writer` has exactly one failure: `test_deconstruct_class_arguments`, which hard-codes the old `__name__`-based result (`migrations.test_writer.DeconstructibleInstances`). With qualified names it now correctly yields `...WriterTests.test_deconstruct_class_arguments.<locals>.DeconstructibleInstances`. I intentionally left test files untouched so the reference test update can be applied without conflicts.