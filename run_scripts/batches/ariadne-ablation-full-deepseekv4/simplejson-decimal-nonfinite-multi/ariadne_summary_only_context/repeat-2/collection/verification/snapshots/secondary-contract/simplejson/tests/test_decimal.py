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

    def test_decimal_nan_allow(self):
        for d, expected in [
                (Decimal('NaN'), 'NaN'),
                (Decimal('sNaN'), 'NaN'),
                (Decimal('Infinity'), 'Infinity'),
                (Decimal('-Infinity'), '-Infinity')]:
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), expected)

    def test_decimal_nan_ignore(self):
        for d in [Decimal('NaN'), Decimal('sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity')]:
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')

    def test_decimal_nan_deny(self):
        for d in [Decimal('NaN'), Decimal('sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity')]:
            self.assertRaises(
                ValueError, json.dumps, d, use_decimal=True, allow_nan=False)
            # allow_nan defaults to False
            self.assertRaises(
                ValueError, json.dumps, d, use_decimal=True)

    def test_decimal_nan_key(self):
        # sNaN is excluded from the key tests: signaling NaN is unhashable
        # in Python, so it can never appear as a dict key. Its normalization
        # to NaN is exercised at the value position above.
        for d, expected in [
                (Decimal('NaN'), 'NaN'),
                (Decimal('Infinity'), 'Infinity'),
                (Decimal('-Infinity'), '-Infinity')]:
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, allow_nan=True),
                '{"%s": 1}' % expected)
        for d in [Decimal('NaN'),
                  Decimal('Infinity'), Decimal('-Infinity')]:
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                '{"null": 1}')
            self.assertRaises(
                ValueError, json.dumps, {d: 1},
                use_decimal=True, allow_nan=False)
            self.assertRaises(
                ValueError, json.dumps, {d: 1}, use_decimal=True)

    def test_decimal_nan_nested(self):
        # Non-finite Decimal values nested inside list/dict structures at
        # arbitrary depth follow the same policy as top-level values, with
        # sNaN normalized to NaN.
        nan = Decimal('NaN')
        snan = Decimal('sNaN')
        inf = Decimal('Infinity')
        neginf = Decimal('-Infinity')

        allow_cases = [
            ([nan], '[NaN]'),
            ([snan], '[NaN]'),
            ([inf], '[Infinity]'),
            ([neginf], '[-Infinity]'),
            ({'a': [inf]}, '{"a": [Infinity]}'),
            ({'b': snan}, '{"b": NaN}'),
            ([{'x': [neginf, snan]}, nan],
             '[{"x": [-Infinity, NaN]}, NaN]'),
            ({'a': [{'b': [neginf]}, inf]},
             '{"a": [{"b": [-Infinity]}, Infinity]}'),
        ]
        for obj, expected in allow_cases:
            self.assertEqual(
                self.dumps(obj, use_decimal=True, allow_nan=True), expected)

        ignore_cases = [
            ([nan], '[null]'),
            ([snan], '[null]'),
            ({'a': [inf, neginf]}, '{"a": [null, null]}'),
            ({'b': snan}, '{"b": null}'),
            ([{'x': [neginf, snan]}, nan],
             '[{"x": [null, null]}, null]'),
        ]
        for obj, expected in ignore_cases:
            self.assertEqual(
                self.dumps(obj, use_decimal=True, ignore_nan=True), expected)

        for obj in [[nan], [snan], [inf], [neginf],
                    {'a': [inf]}, {'b': snan},
                    [{'x': [neginf, snan]}, nan]]:
            self.assertRaises(
                ValueError, json.dumps, obj,
                use_decimal=True, allow_nan=False)
            # allow_nan defaults to False
            self.assertRaises(
                ValueError, json.dumps, obj, use_decimal=True)

    def test_decimal_precision(self):
        for d in map(Decimal, [
                '1.0', '10.00', '1.1',
                '1234567890.1234567890', '500',
                '12345678901234567890.12345678901234567890']):
            self.assertEqual(self.dumps(d, use_decimal=True), str(d))
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), str(d))
