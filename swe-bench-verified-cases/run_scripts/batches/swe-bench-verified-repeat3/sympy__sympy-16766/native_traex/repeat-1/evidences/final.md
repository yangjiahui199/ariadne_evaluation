The fix is complete and verified.

## Change

Added three print methods to `AbstractPythonCodePrinter` in `sympy/printing/pycode.py:301` (inherited by `PythonCodePrinter`, `NumPyPrinter`, `SciPyPrinter`, `MpmathPrinter`, `SymPyPrinter`, and `LambdaPrinter` used by `lambdify`):

```python
def _print_Indexed(self, expr):
    inds = [self._print(i) for i in expr.indices]
    return "%s[%s]" % (self._print(expr.base), ", ".join(inds))

def _print_IndexedBase(self, expr):
    return self._print(expr.label)

def _print_Idx(self, expr):
    return self._print(expr.label)
```

Previously these classes fell through to `_print_not_supported`, producing the `# Not supported in Python: # Indexed` comments. `IndexedBase`/`Idx` printers were also needed so indices and lambdify arguments print cleanly (e.g. `lambdify(p, p[0])` previously emitted warning comments into the generated source and its argument handling).

## Verification

- Issue example: `pycode(p[0])` → `'p[0]'` (no warning comment).
- `pycode(A[i, j])` → `'A[i, j]'`; `pycode(A[Idx('i', 10)])` → `'A[i]'`; `pycode(A)` → `'A'`; `pycode(Sum(A[i], (i, 0, 3)))` → `'(builtins.sum(A[i] for i in range(0, 3+1)))'`.
- `lambdify(p, p[0] + p[1])([10, 20, 30])` → `30`, with no "Not supported" text in the generated source.
- `.swe-bench/run-tests`: 9 passed.
- `test_lambdarepr.py` + `test_lambdify.py`: 66 passed, 35 skipped (missing optional numpy/scipy/tensorflow).
- Full `sympy/printing/tests` run: `test_pycode.py` and all code printers pass; the 13 failures/2 exceptions are pre-existing `test_latex.py`/`test_mathml.py` Python 3.9 incompatibilities unrelated to this change.

The change is left uncommitted in the working tree.