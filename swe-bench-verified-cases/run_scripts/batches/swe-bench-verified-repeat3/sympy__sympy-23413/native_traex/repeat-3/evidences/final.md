## Summary

**Root cause:** `_hermite_normal_form` only iterated over the bottom `min(m, n)` rows. For a tall matrix (`m > n`), if a bottom row failed to produce a pivot (its entries in the candidate columns were zero), the algorithm stopped before ever examining the rows above it. Those upper rows could still supply the missing rank, so their columns were falsely discarded — exactly the issue's `3×2` case where row 0 held the only nonzero entry in column 0.

**Fix** in `sympy/polys/matrices/normalforms.py:207-222`:
- Process **every** row from bottom to top (`range(m - 1, -1, -1)`), not just `min(m, n)`.
- Break early once every column has a pivot (`k == 0`), since no further row can contribute a new pivot; this preserves the existing behavior for full-column-rank tall matrices.

For the issue's input, `hermite_normal_form(Matrix([[1,12],[0,8],[0,5]]))` now returns `[[1,0],[0,8],[0,5]]`, which after the outer flip/transpose gives `[[5,8,0],[0,0,1]]` as expected.

**Tests:** Two existing expectations in `sympy/polys/matrices/tests/test_normalforms.py` and `sympy/matrices/tests/test_normalforms.py` encoded the same rank-loss bug — `[[2,7],[0,0],[0,0]]` (rank 1) was asserted to produce an empty `3×0` result. They now assert the correct `[[1],[0],[0]]`.

**Verification:**
- `.swe-bench/run-tests`: 5 passed
- `sympy/polys/matrices/tests/`: 175 passed
- `sympy/matrices/tests/`: 364 passed, 4 skipped, 4 xfailed
- Number-field module tests: 70 passed
- Doctests for both `normalforms` modules: 4 passed
- Randomized validation (2000 matrices up to 6×6): rank preserved, idempotent, lattice preserved
- Performance sanity check on 200×10 matrices: no regression

All changes are left in the working tree.