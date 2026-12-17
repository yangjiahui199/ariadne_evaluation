The fix is complete and minimal. Summary:

## Change

`astropy/io/fits/card.py` — `_format_float()`:

- Before falling back to the fixed-precision `f"{value:.16G}"` format, it now tries Python's shortest round-trip representation (`str(value)`). If that fits within the 20-character FITS value limit, it is used as-is.
- Because Python/NumPy emit a lowercase `e` in scientific notation while FITS requires uppercase, any `e` is normalized to `E` before the existing decimal-point/exponent normalization logic runs.
- Values whose shortest representation exceeds 20 characters still use the previous `.16G` formatting and truncation path, so unrelated behavior is preserved.

This makes `fits.Card("HIERARCH ESO IFM CL RADIUS", 0.009125, "[m] radius arround actuator to avoid")` produce the full card instead of expanding the value to `0.009124999999999999` and truncating the comment.

## Verification

- Reproduction case now yields:
  `HIERARCH ESO IFM CL RADIUS = 0.009125 / [m] radius arround actuator to avoid    `
- Provided runner `.swe-bench/run-tests`: **174 passed**.
- Full `astropy/io/fits/tests` suite: **985 passed, 25 skipped, 5 xfailed**, with the only failure being the unrelated offline leap-second auto-update test (`IERSStaleWarning: leap-second file is expired`).
- Randomized check over ~300k finite doubles: every formatted value is a valid FITS number ≤20 chars, and every value whose shortest repr fits in 20 chars parses back exactly.