import decimal
import sys
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module

import simplejson as json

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

    # Non-finite Decimal values follow the same allow_nan/ignore_nan policy
    # as floats. sNaN has no JSON token, so it is mapped to NaN.
    NONFINITE_TOKENS = {
        'NaN': 'NaN',
        'sNaN': 'NaN',
        'Infinity': 'Infinity',
        '-Infinity': '-Infinity',
    }
    # sNaN is unhashable (hash(Decimal('sNaN')) raises TypeError), so it
    # cannot be used as a dict key. The key policy tests below cover the
    # three hashable non-finite values.
    NONFINITE_KEYS = {
        'NaN': 'NaN',
        'Infinity': 'Infinity',
        '-Infinity': '-Infinity',
    }

    def _for_each_encoder(self, fn):
        """Run fn() under both the C and pure-Python encoders so that
        both backends are exercised even under plain unittest discover
        (which only hits the C path)."""
        fn()
        json._toggle_speedups(False)
        try:
            fn()
        finally:
            json._toggle_speedups(True)

    def test_decimal_nonfinite_ignore(self):
        for s in self.NONFINITE_TOKENS:
            d = Decimal(s)
            def check(d=d):
                self.assertEqual(
                    self.dumps(d, use_decimal=True, ignore_nan=True), 'null')
            self._for_each_encoder(check)

    def test_decimal_nonfinite_deny(self):
        for s in self.NONFINITE_TOKENS:
            d = Decimal(s)
            def check(d=d):
                self.assertRaises(
                    ValueError, self.dumps, d, use_decimal=True)
                self.assertRaises(
                    ValueError, self.dumps, d, use_decimal=True,
                    allow_nan=False)
            self._for_each_encoder(check)

    def test_decimal_nonfinite_allow(self):
        for s, token in self.NONFINITE_TOKENS.items():
            d = Decimal(s)
            def check(d=d, token=token):
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True), token)
            self._for_each_encoder(check)

    def test_decimal_nonfinite_keys(self):
        for s, token in self.NONFINITE_KEYS.items():
            d = Decimal(s)
            def check(d=d, token=token):
                self.assertRaises(
                    ValueError, self.dumps, {d: 1}, use_decimal=True)
                self.assertEqual(
                    self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                    '{"null": 1}')
                self.assertEqual(
                    self.dumps({d: 1}, use_decimal=True, allow_nan=True),
                    '{"%s": 1}' % token)
            self._for_each_encoder(check)

    def test_decimal_nonfinite_nested(self):
        # Non-finite Decimal values nested at arbitrary container depth
        # follow the same allow_nan/ignore_nan policy as top-level values
        # (AC-8), on both the C and pure-Python encoders.
        for s, token in self.NONFINITE_TOKENS.items():
            d = Decimal(s)
            cases = [
                ([d], '[%s]'),
                ({'x': d}, '{"x": %s}'),
                ([[d]], '[[%s]]'),
                ({'a': [{'b': d}]}, '{"a": [{"b": %s}]}'),
            ]
            def check(d=d, token=token, cases=cases):
                for obj, tmpl in cases:
                    self.assertRaises(
                        ValueError, self.dumps, obj, use_decimal=True)
                    self.assertRaises(
                        ValueError, self.dumps, obj, use_decimal=True,
                        allow_nan=False)
                    self.assertEqual(
                        self.dumps(obj, use_decimal=True, ignore_nan=True),
                        tmpl % 'null')
                    self.assertEqual(
                        self.dumps(obj, use_decimal=True, allow_nan=True),
                        tmpl % token)
            self._for_each_encoder(check)

    def test_float_no_drift(self):
        # AC-9: the Decimal changes must not alter any float encoding path.
        # Finite floats keep their exact repr() on both encoders and must not
        # produce any special token; non-finite floats keep the existing
        # allow_nan/ignore_nan three-state policy unchanged.
        finite_floats = [
            1.0,
            3.14,
            1e-6,
            1617161771.7650001,
            sys.float_info.min,
            sys.float_info.max,
        ]
        nonfinite_floats = [
            (float('nan'), 'NaN'),
            (float('inf'), 'Infinity'),
            (float('-inf'), '-Infinity'),
        ]

        for num in finite_floats:
            def check_finite(num=num):
                encoded = self.dumps(num)
                self.assertEqual(encoded, repr(num))
                for token in ('NaN', 'Infinity', '-Infinity', 'null'):
                    self.assertNotIn(token, encoded)
            self._for_each_encoder(check_finite)

        for f, token in nonfinite_floats:
            def check_nonfinite(f=f, token=token):
                self.assertRaises(ValueError, self.dumps, f)
                self.assertRaises(
                    ValueError, self.dumps, f, allow_nan=False)
                self.assertEqual(self.dumps(f, ignore_nan=True), 'null')
                self.assertEqual(self.dumps(f, allow_nan=True), token)
            self._for_each_encoder(check_nonfinite)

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
