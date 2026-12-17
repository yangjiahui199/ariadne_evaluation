Done. Summary:

## Change

`django/db/models/enums.py:34` — in `ChoicesMeta.__new__`, set `cls.do_not_call_in_templates = True` on every generated choices class:

```python
cls.label = property(lambda self: cls._value2label_map_.get(self.value))
cls.do_not_call_in_templates = True
return enum.unique(cls)
```

This makes `Choices`, `IntegerChoices`, `TextChoices`, and all user-defined subclasses (and the functional API) expose `do_not_call_in_templates = True`, so the template engine's `Variable._resolve_lookup` (`django/template/base.py:852`) no longer invokes the enum class as a zero-argument callable. Setting it on the metaclass after class creation avoids accidentally registering `do_not_call_in_templates` as an enum member (which a plain class-body attribute would have done).

## Verification

- Reproduced the failure before the fix: `{% if year == YearInSchool.FRESHMAN %}` rendered "no match" because resolving `YearInSchool` called the class and failed with a missing `value` argument.
- After the fix the same template renders "match"; the attribute is `True` on the base `Choices`, subclasses, and members, and member lists (`names`, `choices`) are unchanged.
- `.swe-bench/run-tests` (model_enums suite): 17 tests, all OK.
- `template_tests.test_callables`: 4 tests, all OK.

Only the source file was changed; no test files were modified.