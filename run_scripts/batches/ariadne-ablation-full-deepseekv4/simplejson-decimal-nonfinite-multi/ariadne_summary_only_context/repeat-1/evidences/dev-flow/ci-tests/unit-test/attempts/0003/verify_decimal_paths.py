import sys, unittest
import simplejson
from decimal import Decimal

# ---- Part 1: explicit pure-Python path via _toggle_speedups(False) ----
simplejson._toggle_speedups(False)
assert simplejson.encoder.c_make_encoder is None, "expected pure-Python encoder path"
loader = unittest.TestLoader()
suite = unittest.TestSuite()
suite.addTests(loader.loadTestsFromName('simplejson.tests.test_decimal'))
suite.addTests(loader.loadTestsFromName('simplejson.tests.test_float'))
runner = unittest.TextTestRunner(verbosity=2)
res = runner.run(suite)
if not res.wasSuccessful():
    sys.exit(1)

# ---- Part 2: C vs pure-Python parity for non-finite Decimal + finite precision ----
simplejson._toggle_speedups(True)
assert simplejson.encoder.c_make_encoder is not None, "expected C encoder path"

cases_nf = [Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity'), Decimal('-Infinity')]
mismatch_nf = 0
for d in cases_nf:
    for kw in ({'allow_nan': True}, {'ignore_nan': True}, {}):
        simplejson._toggle_speedups(True)
        try:
            c = simplejson.dumps(d, use_decimal=True, **kw)
        except ValueError:
            c = 'ValueError'
        simplejson._toggle_speedups(False)
        try:
            p = simplejson.dumps(d, use_decimal=True, **kw)
        except ValueError:
            p = 'ValueError'
        if c != p:
            mismatch_nf += 1
            print('NONFINITE MISMATCH %r %r -> C=%r PY=%r' % (d, kw, c, p))
simplejson._toggle_speedups(True)
print('nonfinite C-vs-PY mismatches: %d' % mismatch_nf)

# finite precision / trailing zeros must be identical (C and PY both via str())
cases_f = ['1.2300', '100.0100', '0.0000', '10.00', '1234567890.1234567890']
mismatch_f = 0
for s in cases_f:
    d = Decimal(s)
    simplejson._toggle_speedups(True)
    c = simplejson.dumps(d, use_decimal=True)
    simplejson._toggle_speedups(False)
    p = simplejson.dumps(d, use_decimal=True)
    simplejson._toggle_speedups(True)
    if c != p or c != s:
        mismatch_f += 1
        print('FINITE MISMATCH %r -> C=%r PY=%r' % (s, c, p))
print('finite C-vs-PY mismatches: %d' % mismatch_f)

# ---- Part 3: float no-drift parity (C vs PY) ----
import math
floats = [0.0, 1.0, 3.14, 1617161771.7650001, math.pi, 2.5, 1e308, 5e-324,
          -0.0, 100.0, 1.5]
mismatch_float = 0
for f in floats:
    simplejson._toggle_speedups(True)
    c = simplejson.dumps(f, allow_nan=True)
    simplejson._toggle_speedups(False)
    p = simplejson.dumps(f, allow_nan=True)
    simplejson._toggle_speedups(True)
    if c != p:
        mismatch_float += 1
        print('FLOAT MISMATCH %r -> C=%r PY=%r' % (f, c, p))
print('float C-vs-PY mismatches: %d' % mismatch_float)

ok = (res.wasSuccessful() and mismatch_nf == 0 and mismatch_f == 0
      and mismatch_float == 0)
print('PARITY_RESULT:', 'OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
