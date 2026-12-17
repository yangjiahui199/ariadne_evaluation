The fix is complete and verified.

## Change

`astropy/nddata/mixins/ndarithmetic.py:523` — `NDArithmeticMixin._arithmetic_mask` only short-circuited when the *first* operand lacked a mask. When the first operand had a mask but the second did not (`operand.mask is None`), execution fell through to `handle_mask(self.mask, None)`, producing the `TypeError: unsupported operand type(s) for |: 'int' and 'NoneType'`.

The condition now also covers `operand.mask is None`, so the existing mask is deep-copied to the result (consistent with the method's documented behavior and with the mirror case where `self.mask is None`):

```python
elif operand is None or operand.mask is None:
    # If only the first mask is present, return a copy of it. This
    # also covers collapse operations for which ``operand`` is None.
    return deepcopy(self.mask)
```

## Verification

- All four cases from the issue now behave correctly: `mask * const` and `mask * no-mask` return a copy of the existing mask; `no-mask * const` and `no-mask * no-mask` return `None`; `mask * mask` still applies `np.bitwise_or`.
- The `handle_mask` callable is only invoked when both operands actually have masks, and `first_found`, default `np.logical_or`, uncertainty propagation, and collapse operations are unaffected.
- `.swe-bench/run-tests` → **179 passed** (`test_ndarithmetic.py`).
- Full `astropy/nddata` suite → **854 passed**.