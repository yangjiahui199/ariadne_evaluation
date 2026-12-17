Implemented and verified the fix.

## Changes

**`sympy/printing/pycode.py`** — added to `PythonCodePrinter` (inherited by `MpmathPrinter`, `NumPyPrinter`, `SciPyPrinter`, `SymPyPrinter`, and `LambdaPrinter`):

```python
def _print_Indexed(self, expr):
    base, *index = expr.args
    return "{}[{}]".format(str(base), ", ".join([self._print(ind) for ind in index]))

def _print_Idx(self, expr):
    return self._print(expr.label)
```

`_print_Idx` is needed because indices are frequently `Idx` objects; without it, `x[Idx(i)]` would embed a "Not supported in Python" comment inside the generated expression, producing invalid code.

**`sympy/printing/tests/test_pycode.py`** — added `test_Indexed` covering single/multiple indices, `Idx` indices, and `NumPyPrinter` output.

## Verification

- Issue reproduction: `pycode(IndexedBase("p")[0])` now returns `'p[0]'` with no warning comment.
- `lambdify([p, i], p[i], 'math')` now generates valid source (`return (_Dummy_19[i])`) and evaluates correctly.
- `.swe-bench/run-tests` (`test_pycode.py`): 10 passed, including the new test.
- `test_lambdify.py`: 68 passed, 35 skipped (numpy/scipy unavailable locally).
- `test_codeprinter.py` + `codegen/tests/test_ast.py`: 44 passed.
- `test_lambdarepr.py`: 18 passed.

Changes are left uncommitted in the workspace as requested.