The fix is complete and verified.

**Root cause:** `ModelChoiceIteratorValue` defines `__eq__` but not `__hash__`. In Python 3, defining `__eq__` implicitly sets `__hash__ = None`, making instances unhashable — so `value in some_dict` raises `TypeError: unhashable type: 'ModelChoiceIteratorValue'`. Membership in a list only uses `__eq__`, which is why arrays worked but dicts broke.

**Change** in `django/forms/models.py:1174`:
```python
def __hash__(self):
    return hash(self.value)
```
Hashing the underlying value keeps the hash consistent with the existing `__eq__`, which compares against both other `ModelChoiceIteratorValue`s and raw values — so the wrapper works interchangeably as a dict key with its underlying PK.

**Regression test** added in `tests/model_forms/test_modelchoicefield.py`: verifies `hash(value) == hash(pk)` and both lookup directions (`{value: ...}[pk]` and `{pk: ...}[value]`).

**Verification:**
- `.swe-bench/run-tests` → 24 tests, OK (new test included)
- Full `model_forms` package → 177 tests, OK