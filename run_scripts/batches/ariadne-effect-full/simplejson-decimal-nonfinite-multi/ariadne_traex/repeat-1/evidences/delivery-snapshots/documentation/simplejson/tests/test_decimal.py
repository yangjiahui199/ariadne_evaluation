import decimal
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

    def test_decimal_nonfinite_allow(self):
        # allow_nan=True serializes non-finite Decimals to the canonical
        # special tokens, matching float behavior; sNaN normalizes to NaN.
        cases = [
            ('NaN', 'NaN'),
            ('sNaN', 'NaN'),
            ('Infinity', 'Infinity'),
            ('+Infinity', 'Infinity'),
            ('-Infinity', '-Infinity'),
        ]
        for s, expected in cases:
            d = Decimal(s)
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), expected)
            self.assertEqual(
                self.dumps([d], use_decimal=True, allow_nan=True),
                '[%s]' % expected)
            self.assertEqual(
                self.dumps({'x': d}, use_decimal=True, allow_nan=True),
                '{"x": %s}' % expected)

    def test_decimal_nonfinite_ignore(self):
        # ignore_nan=True serializes non-finite Decimals as null.
        for s in ('NaN', 'sNaN', 'Infinity', '+Infinity', '-Infinity'):
            d = Decimal(s)
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')
            self.assertEqual(
                self.dumps([d], use_decimal=True, ignore_nan=True), '[null]')
            self.assertEqual(
                self.dumps({'x': d}, use_decimal=True, ignore_nan=True),
                '{"x": null}')

    def test_decimal_nonfinite_deny(self):
        # By default (allow_nan=False) non-finite Decimals are rejected,
        # matching float behavior.
        for s in ('NaN', 'sNaN', 'Infinity', '+Infinity', '-Infinity'):
            d = Decimal(s)
            for obj in (d, [d], {'x': d}):
                self.assertRaises(ValueError, self.dumps, obj, use_decimal=True)

    def test_decimal_nonfinite_key(self):
        # Non-finite Decimal keys follow the same allow_nan/ignore_nan policy
        # as float keys. (sNaN is excluded: signaling NaN is unhashable and
        # cannot be used as a dict key.)
        for s, expected in [
                ('NaN', 'NaN'),
                ('Infinity', 'Infinity'),
                ('+Infinity', 'Infinity'),
                ('-Infinity', '-Infinity')]:
            d = Decimal(s)
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, allow_nan=True),
                '{"%s": 1}' % expected)
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                '{"null": 1}')
            self.assertRaises(
                ValueError, self.dumps, {d: 1}, use_decimal=True)

    def test_decimal_finite_precision(self):
        # Finite Decimals keep their exact str() representation, including
        # trailing zeros, sign and exponent.
        for s, expected in [
                ('0.00', '0.00'),
                ('1.50', '1.50'),
                ('1.100', '1.100'),
                ('-0', '-0'),
                ('-1.5', '-1.5'),
                ('1234567890.1234567890', '1234567890.1234567890'),
                ('1E+3', '1E+3')]:
            d = Decimal(s)
            self.assertEqual(self.dumps(d, use_decimal=True), expected)
            self.assertEqual(
                self.dumps([d], use_decimal=True), '[%s]' % expected)
            self.assertEqual(
                self.dumps({'x': d}, use_decimal=True),
                '{"x": %s}' % expected)
            self.assertEqual(
                self.dumps({d: d}, use_decimal=True),
                '{"%s": %s}' % (expected, expected))

    def test_float_no_drift(self):
        # Ordinary and non-finite floats keep their existing encoding and
        # allow_nan / ignore_nan three-state behavior; adding Decimal support
        # must not change how floats are serialized.
        self.assertEqual(self.dumps(1.5), '1.5')
        self.assertEqual(self.dumps(2.5e300), '2.5e+300')
        for f, expected in [
                (float('inf'), 'Infinity'),
                (float('-inf'), '-Infinity'),
                (float('nan'), 'NaN')]:
            self.assertEqual(self.dumps(f, allow_nan=True), expected)
            self.assertEqual(self.dumps(f, ignore_nan=True), 'null')
            self.assertRaises(ValueError, self.dumps, f)

    def test_decimal_reload(self):
        # Simulate a subinterpreter that reloads the Python modules but not
        # the C code https://github.com/simplejson/simplejson/issues/34
        global Decimal
        Decimal = reload_module(decimal).Decimal
        import simplejson.encoder
        simplejson.encoder.Decimal = Decimal
        self.test_decimal_roundtrip()
