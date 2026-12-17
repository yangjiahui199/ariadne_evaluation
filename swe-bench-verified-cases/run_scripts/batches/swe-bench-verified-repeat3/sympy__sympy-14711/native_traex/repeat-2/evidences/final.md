Implemented and verified the fix.

## Root cause
`Vector.__add__` unconditionally called `_check_vector(other)`, so any scalar `0` operand raised `TypeError`. This breaks Python's built-in `sum()` (which starts at `0`), as well as `0 + v`, `v - 0`, and `0 - v` (via `__radd__`/`__rsub__` delegation). `Dyadic` had the identical pattern.

## Changes
- `sympy/physics/vector/vector.py`: `Vector.__add__` now treats scalar zero as the additive identity and returns `self` before vector checking.
- `sympy/physics/vector/dyadic.py`: same handling in `Dyadic.__add__`.

Because `__radd__ = __add__` and subtraction delegates through `__add__`, all zero variants are covered by these two changes.

## Verification
- Original repro: `sum([N.x, (0 * N.x)])` now returns `N.x`.
- Checked `v + 0`, `0 + v`, `v - 0`, `0 - v`, `S(0)` operands, zero vectors/dyadics, and that non-zero scalars still raise `TypeError` as before.
- `.swe-bench/run-tests`: 4 passed.
- Full `sympy/physics/vector/tests`: 46 passed.
- `sympy/physics/mechanics/tests` (heavy Vector/Dyadic users): 51 passed, 2 skipped.

Final changes are left in the working tree (only the two source files).