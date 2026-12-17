Done. The fix is a one-line change in `django/db/models/enums.py:34`.

**Change:** `ChoicesMeta.__new__` now sets `cls.do_not_call_in_templates = True` on every choices class it creates. Django's template variable resolution (`django/template/base.py:852`) already checks this attribute before invoking callables, so `YearInSchool` is no longer called with no arguments during template rendering.

Setting it in the metaclass rather than the class body is deliberate: a plain `do_not_call_in_templates = True` in an enum body can be picked up as an enum member by Python's enum machinery, which would pollute `names`/`choices`. Assigning after class creation avoids that and also covers:
- `Choices`, `IntegerChoices`, `TextChoices`
- custom subclasses (e.g. `class Separator(bytes, models.Choices)`)
- classes built via the functional API (`models.IntegerChoices('Place', 'FIRST SECOND THIRD')`)

**Verification:**
- Reproduced the bug first: `{% if student.year_in_school == YearInSchool.FRESHMAN %}` rendered `no` (class was called, `TypeError`, resolved to `string_if_invalid`).
- After the fix it renders `yes`, the negative case renders `no`, and `{{ YearInSchool.FRESHMAN }}|{{ Suit.DIAMOND }}|{{ YearInSchool.FRESHMAN.label }}` renders `FR|1|Freshman`.
- Confirmed no spurious enum member appears in `names` for built-in, custom, and functional-API classes.
- `.swe-bench/run-tests` (model_enums): 17 tests OK.
- Full `template_tests` + `model_enums` suites: 1404 tests OK (3 skipped).

Working tree contains only the intended source change; no test files were modified.