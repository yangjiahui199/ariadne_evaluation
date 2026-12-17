import decimal
from contextlib import contextmanager
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module
from simplejson.tests._helpers import has_speedups

import simplejson as json
import simplejson.encoder


@contextmanager
def _no_speedups():
    """Force the pure-Python encoder for the duration of the block."""
    saved = simplejson.encoder.c_make_encoder
    simplejson._toggle_speedups(False)
    try:
        yield
    finally:
        if saved is not None:
            simplejson._toggle_speedups(True)


class TestDecimal(TestCase):
    NUMS = "1.0", "10.00", "1.1", "1234567890.1234567890", "500"
    def dumps(self, obj, **kw):
        sio = StringIO()
        json.dump(obj, sio, **kw)
        res = json.dumps(obj, **kw)
        self.assertEqual(res, sio.getvalue())
        return res

    def loads(self, s, **kw):
        sio = StringIO(s)
        res = json.loads(s, **kw)
        self.assertEqual(res, json.load(sio, **kw))
        return res

    def _check_both_encoders(self, obj, expect, **kw):
        """Verify `obj` serializes to `expect` on both the C encoder
        (the default when speedups are loaded) and the pure-Python
        encoder, exercising both ``dump`` and ``dumps``."""
        self.assertEqual(self.dumps(obj, **kw), expect)
        if has_speedups():
            with _no_speedups():
                self.assertEqual(self.dumps(obj, **kw), expect)

    def _check_raises_both_encoders(self, exc, obj, **kw):
        self.assertRaises(exc, json.dumps, obj, **kw)
        if has_speedups():
            with _no_speedups():
                self.assertRaises(exc, json.dumps, obj, **kw)

    def test_decimal_encode(self):
        for d in map(Decimal, self.NUMS):
            self.assertEqual(self.dumps(d, use_decimal=True), str(d))

    def test_decimal_decode(self):
        for s in self.NUMS:
            self.assertEqual(self.loads(s, parse_float=Decimal), Decimal(s))

    def test_stringify_key(self):
        for d in map(Decimal, self.NUMS):
            v = {d: d}
            self.assertEqual(
                self.loads(
                    self.dumps(v, use_decimal=True), parse_float=Decimal),
                {str(d): d})

    def test_decimal_roundtrip(self):
        for d in map(Decimal, self.NUMS):
            # The type might not be the same (int and Decimal) but they
            # should still compare equal.
            for v in [d, [d], {'': d}]:
                self.assertEqual(
                    self.loads(
                        self.dumps(v, use_decimal=True), parse_float=Decimal),
                    v)

    def test_decimal_defaults(self):
        d = Decimal('1.1')
        # use_decimal=True is the default
        self.assertRaises(TypeError, json.dumps, d, use_decimal=False)
        self.assertEqual('1.1', json.dumps(d))
        self.assertEqual('1.1', json.dumps(d, use_decimal=True))
        self.assertRaises(TypeError, json.dump, d, StringIO(),
                          use_decimal=False)
        sio = StringIO()
        json.dump(d, sio)
        self.assertEqual('1.1', sio.getvalue())
        sio = StringIO()
        json.dump(d, sio, use_decimal=True)
        self.assertEqual('1.1', sio.getvalue())

    def test_decimal_reload(self):
        # Simulate a subinterpreter that reloads the Python modules but not
        # the C code https://github.com/simplejson/simplejson/issues/34
        global Decimal
        Decimal = reload_module(decimal).Decimal
        import simplejson.encoder
        simplejson.encoder.Decimal = Decimal
        self.test_decimal_roundtrip()

    # Non-finite Decimal values follow the same allow_nan / ignore_nan
    # policy as out of range floats. sNaN collapses to the canonical NaN
    # token, and finite values still preserve their precision.
    NONFINITE = {
        'NaN': 'NaN',
        'sNaN': 'NaN',
        'Infinity': 'Infinity',
        '-Infinity': '-Infinity',
    }
    # sNaN is not hashable, so it cannot be used as a dict key.
    HASHABLE_NONFINITE = {
        'NaN': 'NaN',
        'Infinity': 'Infinity',
        '-Infinity': '-Infinity',
    }

    def test_nonfinite_decimal_allow(self):
        for s, token in self.NONFINITE.items():
            d = Decimal(s)
            self._check_both_encoders(
                d, token, use_decimal=True, allow_nan=True)
            self._check_both_encoders(
                [d], '[%s]' % token, use_decimal=True, allow_nan=True)
            self._check_both_encoders(
                {'': d}, '{"": %s}' % token, use_decimal=True, allow_nan=True)
        for s, token in self.HASHABLE_NONFINITE.items():
            d = Decimal(s)
            self._check_both_encoders(
                {d: 'x'}, '{"%s": "x"}' % token,
                use_decimal=True, allow_nan=True)

    def test_nonfinite_decimal_ignore(self):
        for s in self.NONFINITE:
            d = Decimal(s)
            self._check_both_encoders(
                d, 'null', use_decimal=True, ignore_nan=True)
            self._check_both_encoders(
                [d], '[null]', use_decimal=True, ignore_nan=True)
            self._check_both_encoders(
                {'': d}, '{"": null}', use_decimal=True, ignore_nan=True)

    def test_nonfinite_decimal_deny(self):
        for s in self.NONFINITE:
            d = Decimal(s)
            self._check_raises_both_encoders(
                ValueError, d, use_decimal=True)
            self._check_raises_both_encoders(
                ValueError, [d], use_decimal=True)
            self._check_raises_both_encoders(
                ValueError, {'': d}, use_decimal=True)

    def test_finite_decimal_precision(self):
        # Finite values keep their exact str() representation, including
        # trailing zeros, the sign, and the exponent. Values with more
        # precision than float can represent must not be coerced to float.
        for s in ('0.00', '10.00', '1.10', '0.000', '1E+2', '-0.00',
                  '0.123456789012345678901234567890',
                  '1234567890.1234567890'):
            self._check_both_encoders(Decimal(s), s, use_decimal=True)

    def test_float_no_drift(self):
        # Ordinary floats keep their exact repr in both encoders; the
        # Decimal change must not perturb float serialization.
        for value in (1.5, 1.0, -0.0, 1617161771.7650001, 3.141592653589793):
            self._check_both_encoders(value, repr(value))
        # Degenerate floats keep their existing allow_nan / ignore_nan policy.
        for value, token in (
            (float('inf'), 'Infinity'),
            (float('-inf'), '-Infinity'),
            (float('nan'), 'NaN'),
        ):
            self._check_both_encoders(value, token, allow_nan=True)
            self._check_both_encoders(value, 'null', ignore_nan=True)
            self._check_raises_both_encoders(ValueError, value)
