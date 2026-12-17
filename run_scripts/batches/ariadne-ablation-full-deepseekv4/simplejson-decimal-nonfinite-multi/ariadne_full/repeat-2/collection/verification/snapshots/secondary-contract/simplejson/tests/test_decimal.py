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

    # Non-finite Decimal values follow the same allow_nan/ignore_nan policy
    # as out-of-range floats. sNaN serializes as "NaN" (like a float NaN).
    # sNaN cannot be used as a dict key (Decimal refuses to hash signaling
    # NaNs), so key-position coverage is limited to NaN/Infinity/-Infinity.
    NON_FINITE_NANS = (Decimal('NaN'), Decimal('sNaN'))
    NON_FINITE_INFINITIES = (Decimal('Infinity'), Decimal('-Infinity'))
    NON_FINITE = NON_FINITE_NANS + NON_FINITE_INFINITIES
    NON_FINITE_KEYS = (Decimal('NaN'), Decimal('Infinity'), Decimal('-Infinity'))

    def test_decimal_nan_allow(self):
        for d in self.NON_FINITE_NANS:
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), 'NaN')
        self.assertEqual(
            self.dumps(Decimal('Infinity'), use_decimal=True, allow_nan=True),
            'Infinity')
        self.assertEqual(
            self.dumps(Decimal('-Infinity'), use_decimal=True, allow_nan=True),
            '-Infinity')

    def test_decimal_nan_ignore(self):
        for d in self.NON_FINITE:
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')

    def test_decimal_nan_deny(self):
        for d in self.NON_FINITE:
            # allow_nan=False is the default, so plain use_decimal=True must
            # also reject non-finite values, matching the float path.
            self.assertRaises(ValueError, json.dumps, d, use_decimal=True)
            self.assertRaises(
                ValueError, json.dumps, d, use_decimal=True, allow_nan=False)

    def test_decimal_nan_key_allow(self):
        self.assertEqual(
            self.dumps({Decimal('NaN'): 1}, use_decimal=True, allow_nan=True),
            '{"NaN": 1}')
        self.assertEqual(
            self.dumps(
                {Decimal('Infinity'): 1}, use_decimal=True, allow_nan=True),
            '{"Infinity": 1}')
        self.assertEqual(
            self.dumps(
                {Decimal('-Infinity'): 1}, use_decimal=True, allow_nan=True),
            '{"-Infinity": 1}')

    def test_decimal_nan_key_ignore(self):
        for d in self.NON_FINITE_KEYS:
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                '{"null": 1}')

    def test_decimal_nan_key_deny(self):
        for d in self.NON_FINITE_KEYS:
            self.assertRaises(ValueError, json.dumps, {d: 1}, use_decimal=True)
            self.assertRaises(
                ValueError, json.dumps, {d: 1}, use_decimal=True,
                allow_nan=False)

    def test_decimal_nan_nested_allow(self):
        cases = (
            ([Decimal('NaN')], '[NaN]'),
            ([Decimal('sNaN')], '[NaN]'),
            ({'a': [Decimal('sNaN')]}, '{"a": [NaN]}'),
            ({'k': {'v': Decimal('Infinity')}}, '{"k": {"v": Infinity}}'),
            ([Decimal('-Infinity')], '[-Infinity]'),
        )
        for obj, expected in cases:
            self.assertEqual(
                self.dumps(obj, use_decimal=True, allow_nan=True), expected)

    def test_decimal_nan_nested_ignore(self):
        cases = (
            ([Decimal('NaN')], '[null]'),
            ([Decimal('sNaN')], '[null]'),
            ({'a': [Decimal('sNaN')]}, '{"a": [null]}'),
            ({'k': {'v': Decimal('Infinity')}}, '{"k": {"v": null}}'),
            ([Decimal('-Infinity')], '[null]'),
        )
        for obj, expected in cases:
            self.assertEqual(
                self.dumps(obj, use_decimal=True, ignore_nan=True), expected)

    def test_decimal_nan_nested_deny(self):
        cases = (
            [Decimal('NaN')],
            [Decimal('sNaN')],
            {'a': [Decimal('sNaN')]},
            {'k': {'v': Decimal('Infinity')}},
            [Decimal('-Infinity')],
        )
        for obj in cases:
            self.assertRaises(ValueError, json.dumps, obj, use_decimal=True)
            self.assertRaises(
                ValueError, json.dumps, obj, use_decimal=True,
                allow_nan=False)
