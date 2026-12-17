import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module
from simplejson.tests._helpers import skip_if_speedups_missing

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

    def test_decimal_reload(self):
        # Simulate a subinterpreter that reloads the Python modules but not
        # the C code https://github.com/simplejson/simplejson/issues/34
        global Decimal
        Decimal = reload_module(decimal).Decimal
        import simplejson.encoder
        simplejson.encoder.Decimal = Decimal
        self.test_decimal_roundtrip()

    def test_nonfinite_encode(self):
        # Non-finite Decimal values follow the float allow_nan policy.
        for s, expected in (('NaN', 'NaN'), ('sNaN', 'NaN'),
                            ('Infinity', 'Infinity'),
                            ('-Infinity', '-Infinity')):
            self.assertEqual(
                self.dumps(Decimal(s), use_decimal=True, allow_nan=True),
                expected)
            self.assertEqual(
                self.dumps([Decimal(s)], use_decimal=True, allow_nan=True),
                '[' + expected + ']')
            self.assertEqual(
                self.dumps({'': Decimal(s)}, use_decimal=True, allow_nan=True),
                '{"": ' + expected + '}')

    def test_nonfinite_ignore(self):
        for s in ('NaN', 'sNaN', 'Infinity', '-Infinity'):
            self.assertEqual(
                self.dumps(Decimal(s), use_decimal=True, ignore_nan=True),
                'null')

    def test_nonfinite_deny(self):
        for s in ('NaN', 'sNaN', 'Infinity', '-Infinity'):
            self.assertRaises(ValueError, json.dumps, Decimal(s),
                              use_decimal=True, allow_nan=False)

    def test_nonfinite_key(self):
        # sNaN is not hashable, so it cannot be used as a dict key.
        for s in ('NaN', 'Infinity', '-Infinity'):
            self.assertEqual(
                self.dumps({Decimal(s): 1}, use_decimal=True, allow_nan=True),
                '{"%s": 1}' % s)


class TestDecimalDumps(TestCase):
    """Regression for dumps() Decimal serialization.

    Finite decimals keep exact precision and trailing zeros; non-finite
    decimals (NaN, sNaN, +/- Infinity) follow the same allow_nan /
    ignore_nan policy as floats. The same checks run against both the C
    accelerator and the pure-Python encoder.
    """

    SPECIALS = (
        ('NaN', 'NaN'),
        ('sNaN', 'NaN'),
        ('Infinity', 'Infinity'),
        ('-Infinity', '-Infinity'),
    )

    def _check(self):
        # Finite decimals: exact string, trailing zeros, and no coercion
        # to float (float would lose the trailing zeros and precision).
        for s in ('0.00', '10.00', '1.10', '1234567890.1234567890', '500'):
            d = Decimal(s)
            self.assertEqual(json.dumps(d, use_decimal=True), s)
            self.assertEqual(json.dumps([d], use_decimal=True), '[' + s + ']')
            self.assertEqual(json.dumps({'k': d}, use_decimal=True),
                             '{"k": ' + s + '}')

        # Non-finite decimals: all three policies, top-level and nested.
        for s, expected in self.SPECIALS:
            d = Decimal(s)
            self.assertEqual(
                json.dumps(d, use_decimal=True, allow_nan=True), expected)
            self.assertEqual(
                json.dumps(d, use_decimal=True, ignore_nan=True), 'null')
            self.assertRaises(ValueError, json.dumps, d,
                              use_decimal=True, allow_nan=False)
            self.assertEqual(
                json.dumps([d], use_decimal=True, allow_nan=True),
                '[' + expected + ']')
            self.assertEqual(
                json.dumps({'k': d}, use_decimal=True, allow_nan=True),
                '{"k": ' + expected + '}')

    def test_pure_python_encoder(self):
        json._toggle_speedups(False)
        try:
            self._check()
        finally:
            json._toggle_speedups(True)

    @skip_if_speedups_missing
    def test_c_encoder(self):
        json._toggle_speedups(True)
        try:
            self._check()
        finally:
            json._toggle_speedups(True)
