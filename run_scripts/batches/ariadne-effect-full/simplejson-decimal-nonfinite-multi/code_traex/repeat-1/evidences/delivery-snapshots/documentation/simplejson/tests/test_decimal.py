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

    def test_decimal_reload(self):
        # Simulate a subinterpreter that reloads the Python modules but not
        # the C code https://github.com/simplejson/simplejson/issues/34
        global Decimal
        Decimal = reload_module(decimal).Decimal
        import simplejson.encoder
        simplejson.encoder.Decimal = Decimal
        self.test_decimal_roundtrip()

    # Non-finite Decimal values (NaN/sNaN/Infinity/-Infinity) follow the
    # same allow_nan / ignore_nan rules as floats, on both the C and the
    # pure-Python backends. All NaN variants (including signaling NaN)
    # serialize to the canonical 'NaN' token.
    def test_decimal_nonfinite_allow_nan(self):
        for d, text in ((Decimal('NaN'), 'NaN'),
                        (Decimal('sNaN'), 'NaN'),
                        (Decimal('-sNaN'), 'NaN'),
                        (Decimal('Infinity'), 'Infinity'),
                        (Decimal('-Infinity'), '-Infinity')):
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), text)

    def test_decimal_nonfinite_default_raises(self):
        for d in (Decimal('NaN'), Decimal('sNaN'), Decimal('-sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity')):
            self.assertRaises(ValueError, self.dumps, d, use_decimal=True)

    def test_decimal_nonfinite_ignore_nan(self):
        for d in (Decimal('NaN'), Decimal('sNaN'), Decimal('-sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity')):
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')
            # ignore_nan overrides allow_nan
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True,
                           ignore_nan=True), 'null')

    def test_decimal_nonfinite_key(self):
        # sNaN/-sNaN are omitted: Python raises TypeError when hashing a
        # signaling NaN, so they can never appear as dict keys. The key
        # path therefore only needs to cover hashable non-finite Decimals.
        for d, f in ((Decimal('NaN'), float('nan')),
                     (Decimal('Infinity'), float('inf')),
                     (Decimal('-Infinity'), float('-inf'))):
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, allow_nan=True),
                self.dumps({f: 1}, allow_nan=True))
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                self.dumps({f: 1}, ignore_nan=True))
            self.assertRaises(
                ValueError, self.dumps, {d: 1}, use_decimal=True)

    def test_decimal_nonfinite_nested(self):
        # Exercise the list/dict/top-level value branches.
        self.assertEqual(
            self.dumps([Decimal('NaN')], use_decimal=True, allow_nan=True),
            '[NaN]')
        self.assertEqual(
            self.dumps([Decimal('sNaN')], use_decimal=True, allow_nan=True),
            '[NaN]')
        self.assertEqual(
            self.dumps({'x': Decimal('Infinity')}, use_decimal=True,
                       allow_nan=True),
            '{"x": Infinity}')
        self.assertEqual(
            self.dumps([Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity')],
                       use_decimal=True, ignore_nan=True),
            '[null, null, null]')
        self.assertRaises(
            ValueError, self.dumps, [Decimal('-Infinity')],
            use_decimal=True)

    def test_decimal_finite_precision(self):
        # Finite Decimals keep full precision including trailing zeros.
        self.assertEqual(self.dumps(Decimal('0.00'), use_decimal=True),
                         '0.00')
        self.assertEqual(self.dumps(Decimal('1.10'), use_decimal=True),
                         '1.10')
        self.assertEqual(self.dumps(Decimal('10.00'), use_decimal=True),
                         '10.00')
        self.assertEqual(
            self.dumps(Decimal('1234567890.1234567890'),
                       use_decimal=True),
            '1234567890.1234567890')
