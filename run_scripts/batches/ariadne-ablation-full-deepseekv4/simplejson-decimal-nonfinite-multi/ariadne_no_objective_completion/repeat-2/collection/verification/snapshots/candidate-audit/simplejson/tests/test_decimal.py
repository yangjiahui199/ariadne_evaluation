import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module

import simplejson as json

class TestDecimal(TestCase):
    NUMS = "1.0", "10.00", "1.1", "1234567890.1234567890", "500", "1.50", "0.00"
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

    NONFINITE = (
        (Decimal('NaN'), 'NaN'),
        (Decimal('sNaN'), 'NaN'),
        (Decimal('Infinity'), 'Infinity'),
        (Decimal('-Infinity'), '-Infinity'),
    )

    def test_decimal_nonfinite_deny(self):
        for d, _token in self.NONFINITE:
            self.assertRaises(ValueError, self.dumps, d, use_decimal=True)
            self.assertRaises(ValueError, self.dumps, d, allow_nan=False)

    def test_decimal_nonfinite_ignore(self):
        for d, _token in self.NONFINITE:
            self.assertEqual(self.dumps(d, ignore_nan=True), 'null')
            # ignore_nan takes precedence over allow_nan
            self.assertEqual(
                self.dumps(d, ignore_nan=True, allow_nan=True), 'null')

    def test_decimal_nonfinite_allow(self):
        for d, token in self.NONFINITE:
            self.assertEqual(self.dumps(d, allow_nan=True), token)

    def test_decimal_nonfinite_nested(self):
        for d, token in self.NONFINITE:
            self.assertEqual(self.dumps([d], allow_nan=True), '[%s]' % token)
            self.assertEqual(self.dumps({'': d}, allow_nan=True),
                             '{"": %s}' % token)
            self.assertEqual(self.dumps([d], ignore_nan=True), '[null]')
            self.assertEqual(self.dumps({'': d}, ignore_nan=True),
                             '{"": null}')

    def test_decimal_nonfinite_key(self):
        for d, token in self.NONFINITE:
            if d.is_snan():
                # signaling NaN is unhashable and cannot be a dict key
                continue
            self.assertEqual(self.dumps({d: 1}, allow_nan=True),
                             '{"%s": 1}' % token)
            self.assertEqual(self.dumps({d: 1}, ignore_nan=True),
                             '{"null": 1}')
            self.assertRaises(ValueError, self.dumps, {d: 1})

    def test_decimal_trailing_zeros(self):
        # Finite Decimal values keep str(d): full precision and any existing
        # trailing zeros are preserved, at scalar/nested/key positions.
        # Decimal('0.00') is finite (zero with trailing zeros) and
        # '1234567890.1234567890' exercises multi-digit significant figures;
        # neither may pass through float first.
        for s in ("1.0", "1.50", "10.00", "0.00", "1234567890.1234567890"):
            d = Decimal(s)
            self.assertEqual(self.dumps(d, use_decimal=True), s)
            self.assertEqual(self.dumps([d], use_decimal=True), '[%s]' % s)
            self.assertEqual(self.dumps({'': d}, use_decimal=True),
                             '{"": %s}' % s)
            self.assertEqual(self.dumps({d: 1}, use_decimal=True),
                             '{"%s": 1}' % s)

    def test_float_no_drift(self):
        # The Decimal stringification changes must not perturb the existing
        # float path; verify with use_decimal both on and off.
        for f in (0.0, 1.5, -2.75, 1e100):
            expected = repr(f)
            self.assertEqual(self.dumps(f), expected)
            self.assertEqual(self.dumps(f, use_decimal=False), expected)
            self.assertEqual(self.dumps(f, use_decimal=True), expected)
        for f in (float('nan'), float('inf'), float('-inf')):
            self.assertRaises(ValueError, self.dumps, f)
            self.assertRaises(ValueError, self.dumps, f, use_decimal=False)
            self.assertEqual(self.dumps(f, ignore_nan=True), 'null')
            self.assertEqual(
                self.dumps(f, ignore_nan=True, use_decimal=False), 'null')
        self.assertEqual(self.dumps(float('nan'), allow_nan=True), 'NaN')
        self.assertEqual(self.dumps(float('inf'), allow_nan=True), 'Infinity')
        self.assertEqual(self.dumps(float('-inf'), allow_nan=True), '-Infinity')
        self.assertEqual(
            self.dumps(float('nan'), allow_nan=True, use_decimal=False), 'NaN')

