Implemented `OrderedSet.__reversed__()` in `django/utils/datastructures.py:28`:

```python
def __reversed__(self):
    return reversed(self.dict)
```

Since `OrderedSet` stores items as keys in an insertion-ordered dict, reversing the dict yields the elements in reverse insertion order, supporting `reversed(ordered_set)` natively.

Also added a regression test `test_reversed` in `tests/utils_tests/test_datastructures.py`.

Verification: `.swe-bench/run-tests utils_tests.test_datastructures` — 44 tests passed, including the new `test_reversed`. Changes are left uncommitted in the working tree.