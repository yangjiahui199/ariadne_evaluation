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

    def test_decimal_nonfinite_allow(self):
        for d, text in (
                (Decimal('NaN'), 'NaN'),
                (Decimal('sNaN'), 'NaN'),
                (Decimal('-sNaN'), 'NaN'),
                (Decimal('Infinity'), 'Infinity'),
                (Decimal('+Infinity'), 'Infinity'),
                (Decimal('-Infinity'), '-Infinity')):
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), text)

    def test_decimal_nonfinite_ignore(self):
        for d in (Decimal('NaN'), Decimal('sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity')):
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')

    def test_decimal_nonfinite_deny(self):
        for d in (Decimal('NaN'), Decimal('sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity')):
            self.assertRaises(ValueError, self.dumps, d, use_decimal=True,
                              allow_nan=False)
            self.assertRaises(ValueError, json.dumps, d, use_decimal=True)

    def test_decimal_nonfinite_nested(self):
        self.assertEqual(
            self.dumps([Decimal('Infinity'), Decimal('NaN')],
                       use_decimal=True, allow_nan=True),
            '[Infinity, NaN]')
        self.assertEqual(
            self.dumps({'x': Decimal('-Infinity')},
                       use_decimal=True, allow_nan=True),
            '{"x": -Infinity}')
        self.assertEqual(
            self.dumps({'a': [Decimal('sNaN')]},
                       use_decimal=True, allow_nan=True),
            '{"a": [NaN]}')
        self.assertEqual(
            self.dumps([Decimal('NaN')], use_decimal=True, ignore_nan=True),
            '[null]')

    def test_decimal_nonfinite_key(self):
        self.assertEqual(
            self.dumps({Decimal('Infinity'): 1},
                       use_decimal=True, allow_nan=True),
            '{"Infinity": 1}')
        self.assertRaises(ValueError, self.dumps, {Decimal('NaN'): 1},
                          use_decimal=True, allow_nan=False)

    def _dumps_both_encoders(self, obj, **kw):
        """Serialize obj under both backends, returning (c_output, py_output)."""
        from simplejson import encoder
        if encoder.c_make_encoder is None:
            self.skipTest("C Extension not available")
        c_output = self.dumps(obj, **kw)
        json._toggle_speedups(False)
        try:
            py_output = self.dumps(obj, **kw)
        finally:
            json._toggle_speedups(True)
        return c_output, py_output

    def test_finite_decimal_precision_both_encoders(self):
        # Finite decimals keep their exact precision and trailing zeros,
        # identically under the C and pure-Python backends.
        for d in map(Decimal, self.NUMS):
            c_output, py_output = self._dumps_both_encoders(
                d, use_decimal=True)
            self.assertEqual(c_output, str(d))
            self.assertEqual(py_output, str(d))
        # Zero with trailing zeros stays a finite Decimal, never a float.
        c_output, py_output = self._dumps_both_encoders(
            Decimal('0.00'), use_decimal=True)
        self.assertEqual(c_output, '0.00')
        self.assertEqual(py_output, '0.00')
        c_output, py_output = self._dumps_both_encoders(
            [Decimal('10.00'), {'k': Decimal('1.1')}], use_decimal=True)
        self.assertEqual(c_output, '[10.00, {"k": 1.1}]')
        self.assertEqual(py_output, c_output)

    def test_float_no_drift_both_encoders(self):
        # Ordinary floats are unaffected by the Decimal changes: both
        # backends still emit the same repr-based representation.
        for f in (1.1, 2.0, 0.5, -3.25, 1e100, 1234567890.123456789):
            c_output, py_output = self._dumps_both_encoders(f)
            self.assertEqual(c_output, repr(f))
            self.assertEqual(py_output, repr(f))

    def _assert_raises_both_encoders(self, exc, obj, **kw):
        """Assert obj raises exc under both the C and pure-Python backends."""
        from simplejson import encoder
        if encoder.c_make_encoder is None:
            self.skipTest("C Extension not available")
        self.assertRaises(exc, self.dumps, obj, **kw)
        json._toggle_speedups(False)
        try:
            self.assertRaises(exc, self.dumps, obj, **kw)
        finally:
            json._toggle_speedups(True)

    def test_decimal_nonfinite_policies_both_encoders(self):
        # NaN / sNaN / +/-Infinity follow the allow_nan, ignore_nan, and
        # deny policies identically under the C and pure-Python backends.
        specials = (
            (Decimal('NaN'), 'NaN'),
            (Decimal('sNaN'), 'NaN'),
            (Decimal('Infinity'), 'Infinity'),
            (Decimal('-Infinity'), '-Infinity'),
        )
        for d, allow_text in specials:
            c_output, py_output = self._dumps_both_encoders(
                d, use_decimal=True, allow_nan=True)
            self.assertEqual(c_output, allow_text)
            self.assertEqual(py_output, allow_text)

            c_output, py_output = self._dumps_both_encoders(
                d, use_decimal=True, ignore_nan=True)
            self.assertEqual(c_output, 'null')
            self.assertEqual(py_output, 'null')

            self._assert_raises_both_encoders(
                ValueError, d, use_decimal=True, allow_nan=False)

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
