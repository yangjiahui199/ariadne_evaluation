The task is complete. Here's a summary:

## Fix

**`django/db/models/enums.py`** — In `ChoicesMeta.__new__`, after the enum class is created, set:

```python
cls.do_not_call_in_templates = True
```

Setting it in the metaclass (rather than in the `Choices` class body) ensures:
- The flag lands on every `Choices` subclass (`IntegerChoices`, `TextChoices`, custom mixed-in enums) **and** classes created via the functional API (`models.IntegerChoices('Place', ...)`).
- No phantom enum member is created — a plain `do_not_call_in_templates = True` in an enum class body would be treated by `enum` as a member and pollute `choices`/`labels`/`values`/`names`.

Templates no longer call the enum class (which failed with a missing `value` argument); class and member attribute lookup now works normally.

## Verification

- `{% if year == YearInSchool.FRESHMAN %}` renders `freshman` with `year='FR'`.
- Member rendering works: `{{ YearInSchool.FRESHMAN }}|{{ YearInSchool.FRESHMAN.label }}|{{ Suit.DIAMOND }}` → `FR|Freshman|1`.
- `choices`, `labels`, `values`, `names` are unchanged, and functional-API enums also carry the flag.
- Ran the relevant local suites via `.swe-bench/run-tests` (`model_enums.tests`, `template_tests.test_callables`, `migrations.test_writer`, `model_fields.tests`, `model_fields.test_integerfield`, `model_fields.test_charfield`): **162 tests passed** (1 skipped).