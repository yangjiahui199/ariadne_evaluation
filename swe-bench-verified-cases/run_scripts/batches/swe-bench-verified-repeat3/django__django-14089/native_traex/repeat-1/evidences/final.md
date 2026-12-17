Implemented the fix for `OrderedSet` reversibility.

**Changes:**
- `django/utils/datastructures.py:28` — added `__reversed__()` returning `reversed(self.dict)`, so `reversed(OrderedSet(...))` yields items in reverse insertion order. Python ≥3.8 is required by this Django version, so reversing the backing dict directly is supported.
- `tests/utils_tests/test_datastructures.py:58` — added `test_reversed` covering a populated set and an empty set.

**Verification:** `.swe-bench/run-tests` ran all 44 tests in `utils_tests.test_datastructures`, including the new `test_reversed` — all passed.