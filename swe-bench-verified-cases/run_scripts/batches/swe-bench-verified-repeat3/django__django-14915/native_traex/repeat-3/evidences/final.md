Fixed. `ModelChoiceIteratorValue` defines `__eq__` (comparing against its wrapped `value`), which caused Python to set `__hash__ = None` and make instances unhashable. Adding `__hash__` returning `hash(self.value)` makes it consistent with equality, so custom widgets can use the value in dict membership checks like `if value in self.show_fields` keyed by raw model values.

Verification:
- Direct check: `ModelChoiceIteratorValue(1, obj)` hashes like `1`, is found in `{1: [...]}`, and equals `1`.
- `.swe-bench/run-tests` (`model_forms.test_modelchoicefield`): 23 tests OK.
- Broader `model_forms`: 176 tests OK; `forms_tests.widget_tests`: 200 tests OK.

The change is left in the working tree at `django/forms/models.py:1174`.