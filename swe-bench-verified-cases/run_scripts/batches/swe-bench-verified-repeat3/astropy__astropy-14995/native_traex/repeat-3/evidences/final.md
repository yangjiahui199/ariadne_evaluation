The fix is complete. Summary:

## Problem
In `astropy/nddata/mixins/ndarithmetic.py`, `NDArithmeticMixin._arithmetic_mask` handled the case where the *first* operand had no mask (returning a copy of the second operand's mask), but when the *second* operand had no mask (`operand.mask is None`), it fell through to calling `handle_mask(self.mask, None)`. With `handle_mask=np.bitwise_or`, this raised `TypeError: unsupported operand type(s) for |: 'int' and 'NoneType'`. The docstring already specified the intended behavior: "If only one mask was present this mask is returned."

## Fix
`astropy/nddata/mixins/ndarithmetic.py:523` — the branch that copies `self.mask` now also triggers when the operand exists but has no mask:

```python
elif operand is None or operand.mask is None:
    # Make a copy so there is no reference in the result.
    return deepcopy(self.mask)
```

This covers collapse operations (`operand is None`) and binary operations with a mask-less second operand, preserving the copy semantics (no shared reference) and leaving `handle_mask` callables to be invoked only when both masks exist.

## Verification
- All reproduction cases from the issue now behave as expected: `mask * constant`, `mask * no mask`, and `no mask * mask` return the existing mask; both-maskless cases return `None`; `mask * mask` still applies `bitwise_or`.
- Confirmed the returned mask is an independent copy.
- `.swe-bench/run-tests`: 179 passed.
- Full `astropy/nddata` suite: 854 passed, no regressions.