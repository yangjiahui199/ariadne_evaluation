Fixed. `ModelChoiceIteratorValue` defined `__eq__` without `__hash__`, so Python set `__hash__ = None`, making values unhashable and breaking dict lookups such as `value in self.show_fields`.

**Change** (`django/forms/models.py:1174`):
```python
def __hash__(self):
    return hash(self.value)
```

This keeps hash consistent with the existing `__eq__`, which compares against the wrapped value (including another `ModelChoiceIteratorValue`), so both `value in {1: ...}` and direct hash comparisons work.

Added a regression test (`tests/model_forms/test_modelchoicefield.py:308`) covering hash equality with the wrapped PK and dict membership.

**Verification:**
- `.swe-bench/run-tests`: 24 tests passed
- Full `model_forms` suite: 177 tests passed