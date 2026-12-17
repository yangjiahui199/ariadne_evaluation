"""Dual-backend parity check for Decimal finite precision / trailing zeros,
non-finite Decimal three-state policy, and float no-drift.

Runs the same assertions with the C extension enabled (C encoder path) and
disabled (pure Python encoder path), then asserts both backends produce
identical results and that the expected backend was actually active.
"""
import os
import sys
from decimal import Decimal

# Ensure the project root is importable regardless of the working directory.
_WORKSPACE = os.path.abspath(__file__)
for _ in range(7):
    _WORKSPACE = os.path.dirname(_WORKSPACE)
sys.path.insert(0, _WORKSPACE)

import simplejson


def dumps(obj, **kw):
    return simplejson.dumps(obj, use_decimal=True, **kw)


def run_checks():
    out = {}

    # Finite Decimal precision / trailing zeros (AC-4)
    finite = [
        ('1.50', '1.50'),
        ('1.100', '1.100'),
        ('-0', '-0'),
        ('-1.5', '-1.5'),
        ('1234567890.1234567890', '1234567890.1234567890'),
        ('1E+3', '1E+3'),
    ]
    for s, exp in finite:
        d = Decimal(s)
        assert dumps(d) == exp, (s, dumps(d), exp)
        assert dumps([d]) == '[%s]' % exp, (s, 'list')
        assert dumps({'x': d}) == '{"x": %s}' % exp, (s, 'dict value')
        assert dumps({d: d}) == '{"%s": %s}' % (exp, exp), (s, 'dict key')
    out['finite_decimal'] = 'ok'

    # Non-finite Decimal three-state policy (AC-1, AC-2)
    nonfinite = [
        ('NaN', 'NaN'),
        ('sNaN', 'NaN'),
        ('Infinity', 'Infinity'),
        ('+Infinity', 'Infinity'),
        ('-Infinity', '-Infinity'),
    ]
    for s, token in nonfinite:
        d = Decimal(s)
        try:
            dumps(d)
            raise AssertionError('%s: default should raise ValueError' % s)
        except ValueError:
            pass
        assert dumps(d, ignore_nan=True) == 'null', (s, 'ignore')
        assert dumps([d], ignore_nan=True) == '[null]', (s, 'ignore list')
        assert dumps({'x': d}, ignore_nan=True) == '{"x": null}', (s, 'ignore dict')
        assert dumps(d, allow_nan=True) == token, (s, 'allow', dumps(d, allow_nan=True), token)
        assert dumps([d], allow_nan=True) == '[%s]' % token, (s, 'allow list')
        assert dumps({'x': d}, allow_nan=True) == '{"x": %s}' % token, (s, 'allow dict')
    out['nonfinite_decimal_three_state'] = 'ok'

    # Non-finite Decimal as dict key (AC-3); sNaN excluded (unhashable)
    for s, token in [('NaN', 'NaN'), ('Infinity', 'Infinity'),
                     ('+Infinity', 'Infinity'), ('-Infinity', '-Infinity')]:
        d = Decimal(s)
        assert dumps({d: 1}, allow_nan=True) == '{"%s": 1}' % token, (s, 'key allow')
        assert dumps({d: 1}, ignore_nan=True) == '{"null": 1}', (s, 'key ignore')
        try:
            dumps({d: 1})
            raise AssertionError('%s: default should raise ValueError' % s)
        except ValueError:
            pass
    out['nonfinite_decimal_key'] = 'ok'

    # Float no-drift (AC-9)
    assert dumps(1.5) == '1.5'
    assert dumps(2.5e300) == '2.5e+300'
    for f, token in [(float('inf'), 'Infinity'), (float('-inf'), '-Infinity'),
                     (float('nan'), 'NaN')]:
        assert dumps(f, allow_nan=True) == token, (f, 'float allow')
        assert dumps(f, ignore_nan=True) == 'null', (f, 'float ignore')
        try:
            dumps(f)
            raise AssertionError('%s: default should raise ValueError' % f)
        except ValueError:
            pass
    out['float_no_drift'] = 'ok'

    return out


def main():
    simplejson._toggle_speedups(True)
    c_backend = 'C' if simplejson.encoder.c_make_encoder is not None else 'PURE'
    c_result = run_checks()

    simplejson._toggle_speedups(False)
    py_backend = 'C' if simplejson.encoder.c_make_encoder is not None else 'PURE'
    py_result = run_checks()
    simplejson._toggle_speedups(True)

    print('c_backend =', c_backend)
    print('py_backend =', py_backend)
    print('c_result == py_result:', c_result == py_result)
    assert c_backend == 'C' and py_backend == 'PURE', (c_backend, py_backend)
    assert c_result == py_result, 'backend mismatch'
    print('PARITY OK:', c_result)


if __name__ == '__main__':
    main()
