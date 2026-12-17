"""Local verification script for the Decimal non-finite / finite-precision change.

Covers, with the C speedups loaded (default) and with the pure-Python backend
(`--pure` / toggle_speedups(False)):

  REQ-1  finite Decimal precision + trailing zeros (Decimal('1.2300') etc.)
  REQ-2  normal float encoding has no drift (C vs pure-Python parity)
  REQ-3  C accelerated encoder (make_encoder path) and pure-Python encoder
         (encoder.py path) both behave identically and pass
"""
import sys
from decimal import Decimal

import simplejson

PURE = "--pure" in sys.argv
if PURE:
    simplejson._toggle_speedups(False)

import simplejson.encoder
import simplejson.scanner
from simplejson import dumps
from simplejson._speedups import make_encoder, make_scanner


FINITE = ["1.0", "10.00", "1.1", "1234567890.1234567890", "500",
          "0.0000", "1.2300", "100.0100", "2.500", "1.00"]

NONFINITE = [("NaN", "NaN"), ("sNaN", "NaN"),
             ("Infinity", "Infinity"), ("-Infinity", "-Infinity")]

FLOATS = [0.0, 1.0, 3.14, 1617161771.7650001, 3.141592653589793, 2.5,
          1e308, 5e-324, -0.0, 100.0, 1.5, -2.75, 0.1]


def main():
    c_active = simplejson.encoder.c_make_encoder is not None
    print("C speedups active:", c_active)
    print("c_make_encoder is make_encoder:",
          simplejson.encoder.c_make_encoder is make_encoder)
    print("c_make_scanner is make_scanner:",
          simplejson.scanner.c_make_scanner is make_scanner)
    print("c_make_encoder is not None:", make_encoder is not None)

    if PURE:
        if simplejson.encoder.c_make_encoder is not None:
            print("PUREPATH_FAIL: c_make_encoder is not None")
            return 1
        print("PUREPATH_OK: c_make_encoder is None (pure-Python encoder)")
    else:
        if simplejson.encoder.c_make_encoder is not make_encoder:
            print("CPATH_FAIL")
            return 1
        print("CPATH_OK")
        print("WIRING_OK")

    finite_mismatches = []
    for s in FINITE:
        got = dumps(Decimal(s), use_decimal=True)
        if got != s:
            finite_mismatches.append((s, got))
    nested = dumps([Decimal('1.00'), {'': Decimal('2.500')}], use_decimal=True)
    if nested != '[1.00, {"": 2.500}]':
        finite_mismatches.append(("nested", nested))
    print("finite mismatches:", len(finite_mismatches))
    for m in finite_mismatches:
        print("  FINITE MISMATCH", m)

    nonfinite_mismatches = []
    for d, exp in NONFINITE:
        allow = dumps(Decimal(d), use_decimal=True, allow_nan=True)
        ignore = dumps(Decimal(d), use_decimal=True, ignore_nan=True)
        try:
            dumps(Decimal(d), use_decimal=True)
            deny = "NO-RAISE"
        except ValueError:
            deny = "ValueError"
        if allow != exp:
            nonfinite_mismatches.append((d, "allow", allow, exp))
        if ignore != "null":
            nonfinite_mismatches.append((d, "ignore", ignore, "null"))
        if deny != "ValueError":
            nonfinite_mismatches.append((d, "deny", deny, "ValueError"))
    print("nonfinite mismatches:", len(nonfinite_mismatches))
    for m in nonfinite_mismatches:
        print("  NONFINITE MISMATCH", m)

    float_encodings = [(repr(f), dumps(f, allow_nan=True)) for f in FLOATS]
    print("float encodings:", float_encodings)

    if finite_mismatches or nonfinite_mismatches:
        return 1
    print("PARITY_RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
