Fixed. Root cause and verification:

**Root cause** — `Vector.__add__` (also bound as `__radd__`) unconditionally called `_check_vector(other)`, so `0 + N.x` (Python's `sum()` starts with int `0`) raised `TypeError`. The same hit `N.x + 0`, `N.x + S(0)`, and `N.x - 0` (since `__sub__`/`__rsub__` route through `__add__`).

**Change** — `sympy/physics/vector/vector.py:58`: restore the zero shortcut in `__add__`:

```python
def __add__(self, other):
    """The add operator for Vector. """
    if other == 0:
        return self
    other = _check_vector(other)
    return Vector(self.args + other.args)
```

**Verified**
- Issue example `sum([N.x, 0 * N.x])` → `N.x`
- `0 + N.x`, `N.x + 0`, `N.x + S(0)`, `S(0) + N.x`, `N.x - 0`, `0 - N.x`, and zero-`Vector` operands all work and return `Vector`s
- Invalid operands (`1`, `'a'`, `Matrix([0,0,0])`, `ReferenceFrame`) still raise `TypeError`
- `.swe-bench/run-tests`: 4 passed
- Full `sympy/physics/vector/tests`: 46 passed, no failures

Only the source file is modified; test files are untouched.