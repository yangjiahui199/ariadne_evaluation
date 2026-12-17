Implemented and verified the fix.

## Change

`sympy/printing/pycode.py` — added `Indexed` support to `AbstractPythonCodePrinter` (inherited by `PythonCodePrinter`, `NumPyPrinter`, `SciPyPrinter`, `MpmathPrinter`, `SymPyPrinter`, `TensorflowPrinter`):

```python
def _print_Indexed(self, expr):
    base, index = expr.args[0], expr.args[1:]
    return "{}[{}]".format(str(base), ", ".join([self._print(ind) for ind in index]))

def _print_Idx(self, expr):
    return self._print(expr.label)
```

Notes:
- `_print_Indexed` follows the fix proposed in the issue; the starred-assignment form was written with args slicing because this snapshot still tests Python 2.7 (`.travis.yml`).
- `_print_Idx` was added so `Indexed` objects using `Idx` indices print cleanly too (`A[Idx('i', 3)]` → `A[i]`) instead of emitting a "Not supported" warning.
- No tests or other files were modified.

## Verification

- `pycode(p[0])` now returns `'p[0]'` (previously prefixed with `# Not supported in Python: # Indexed`).
- Multi-index/symbolic/Idx cases verified: `A[i, j]`, `A[i + 1, 2*j]`, `B[1, 2, 3]`, `A[i, j]` for `Idx`.
- `NumPyPrinter`, `SciPyPrinter`, `MpmathPrinter`, `SymPyPrinter` all print `A[i, j]`.
- `lambdify((A, i, j), A[i, j])` now generates clean `return (_Dummy[i, j])` code and executes correctly.
- `.swe-bench/run-tests`: **9 passed** (`sympy/printing/tests/test_pycode.py`).
- `sympy/utilities/tests/test_lambdify.py`: **58 passed, 35 skipped**.