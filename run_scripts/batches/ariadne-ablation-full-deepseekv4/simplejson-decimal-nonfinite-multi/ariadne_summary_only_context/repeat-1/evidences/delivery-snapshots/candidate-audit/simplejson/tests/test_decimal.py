import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module

import simplejson as json

from simplejson.tests._helpers import has_speedups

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

    def _both_encoders(self, fn):
        """Run ``fn`` with the default C encoder and again with the
        pure-Python encoder so that ``python3 -m unittest discover``
        exercises both Decimal serialization paths when the C extension is
        available. The C encoder is restored afterwards."""
        fn()
        if has_speedups():
            json._toggle_speedups(False)
            try:
                fn()
            finally:
                json._toggle_speedups(True)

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

    def test_decimal_precision(self):
        # Finite decimals serialize with full precision, matching str() and
        # preserving significant digits and trailing zeros.
        def check():
            for s in ("1.0", "10.00", "1.1", "1234567890.1234567890",
                      "500", "0.0000", "1.2300", "100.0100"):
                d = Decimal(s)
                self.assertEqual(self.dumps(d, use_decimal=True), s)
        self._both_encoders(check)

    def test_decimal_precision_nested(self):
        obj = [Decimal('1.00'), {'': Decimal('2.500')}]
        self._both_encoders(lambda: self.assertEqual(
            self.dumps(obj, use_decimal=True),
            '[1.00, {"": 2.500}]'))

    def test_decimal_nonfinite_allow(self):
        def check():
            for d, expected in ((Decimal('NaN'), 'NaN'),
                                (Decimal('sNaN'), 'NaN'),
                                (Decimal('Infinity'), 'Infinity'),
                                (Decimal('-Infinity'), '-Infinity')):
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True), expected)
        self._both_encoders(check)

    def test_decimal_nonfinite_deny(self):
        def check():
            for d in (Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity'),
                      Decimal('-Infinity')):
                self.assertRaises(ValueError, self.dumps, d, use_decimal=True)
                self.assertRaises(
                    ValueError, self.dumps, d, use_decimal=True,
                    allow_nan=False)
        self._both_encoders(check)

    def test_decimal_nonfinite_ignore(self):
        def check():
            for d in (Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity'),
                      Decimal('-Infinity')):
                self.assertEqual(
                    self.dumps(d, use_decimal=True, ignore_nan=True), 'null')
                # ignore_nan overrides allow_nan.
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True,
                               ignore_nan=True),
                    'null')
        self._both_encoders(check)

    def test_decimal_nonfinite_nested(self):
        obj = [Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity'),
               Decimal('-Infinity')]

        def check():
            self.assertEqual(
                self.dumps(obj, use_decimal=True, allow_nan=True),
                '[NaN, NaN, Infinity, -Infinity]')
            self.assertEqual(
                self.dumps(obj, use_decimal=True, ignore_nan=True),
                '[null, null, null, null]')
            self.assertRaises(
                ValueError, self.dumps, obj, use_decimal=True)
        self._both_encoders(check)

    def test_decimal_nonfinite_key(self):
        # Non-finite Decimal keys follow the same policy as float keys.
        def check():
            self.assertEqual(
                self.dumps({Decimal('Infinity'): 1}, use_decimal=True,
                           allow_nan=True),
                '{"Infinity": 1}')
            self.assertEqual(
                self.dumps({Decimal('NaN'): 1}, use_decimal=True,
                           allow_nan=True),
                '{"NaN": 1}')
            self.assertRaises(
                ValueError, self.dumps, {Decimal('Infinity'): 1},
                use_decimal=True)
            self.assertRaises(
                ValueError, self.dumps, {Decimal('NaN'): 1}, use_decimal=True)
        self._both_encoders(check)

    def test_decimal_reload(self):
        # Simulate a subinterpreter that reloads the Python modules but not
        # the C code https://github.com/simplejson/simplejson/issues/34
        global Decimal
        Decimal = reload_module(decimal).Decimal
        import simplejson.encoder
        simplejson.encoder.Decimal = Decimal
        self.test_decimal_roundtrip()
