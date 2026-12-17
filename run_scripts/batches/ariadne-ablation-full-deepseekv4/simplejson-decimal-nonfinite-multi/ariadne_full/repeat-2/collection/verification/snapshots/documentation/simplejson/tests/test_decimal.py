import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module

import simplejson as json
from simplejson.tests._helpers import skip_if_speedups_missing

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

    # Finite Decimal values keep their full precision and existing trailing
    # zeros via str(value); no float() round-trip may drop them. Includes
    # Decimal('0.00') (trailing zeros must survive, not collapse to '0') and
    # the many-significant-digit Decimal('1234567890.1234567890').
    TRAILING_ZEROS = ('1.50', '1.0', '10.00', '100.500', '1.10', '2.00',
                      '0.00', '1234567890.1234567890')

    def test_decimal_preserves_trailing_zeros(self):
        # Decimal('1.50') must serialize as '1.50', not '1.5'.
        for s in self.TRAILING_ZEROS:
            d = Decimal(s)
            self.assertEqual(self.dumps(d, use_decimal=True), str(d))
        self.assertEqual(self.dumps(Decimal('1.50'), use_decimal=True), '1.50')
        # Decimal('0.00') keeps its trailing zeros (not collapsed to '0') and
        # many-significant-digit Decimals keep their full precision.
        self.assertEqual(self.dumps(Decimal('0.00'), use_decimal=True), '0.00')
        self.assertEqual(
            self.dumps(Decimal('1234567890.1234567890'), use_decimal=True),
            '1234567890.1234567890')

    def test_decimal_preserves_precision_nested(self):
        # Trailing zeros are preserved for values nested in lists/dicts and
        # for dict keys, matching the top-level value behavior.
        for s in ('1.50', '10.00', '100.500', '0.00',
                  '1234567890.1234567890'):
            d = Decimal(s)
            self.assertEqual(
                self.dumps([d], use_decimal=True), '[' + str(d) + ']')
            self.assertEqual(
                self.dumps({'v': d}, use_decimal=True),
                '{"v": ' + str(d) + '}')
            self.assertEqual(
                self.dumps({d: 'x'}, use_decimal=True),
                '{"' + str(d) + '": "x"}')

    def test_float_no_drift(self):
        # The Decimal changes must not alter ordinary float serialization.
        for f, expected in ((1.5, '1.5'), (3.1, '3.1'),
                            (-2.5, '-2.5'), (0.0, '0.0')):
            self.assertEqual(self.dumps(f), expected)
        # High-precision finite floats still round-trip (same semantics as
        # test_float.test_floats, which exercises the float path).
        for f in (1617161771.7650001,):
            self.assertEqual(float(self.dumps(f)), f)
        self.assertEqual(self.dumps(float('inf'), allow_nan=True), 'Infinity')
        self.assertEqual(self.dumps(float('-inf'), allow_nan=True), '-Infinity')
        self.assertEqual(self.dumps(float('nan'), allow_nan=True), 'NaN')


class TestDecimalBackends(TestCase):
    """Both encoders (pure-Python ``simplejson/encoder.py`` and C
    ``simplejson/_speedups.c``) must serialize Decimal identically.

    ``python3 -m unittest discover -s simplejson/tests`` loads the C encoder
    by default. This test verifies the C extension is wired in, then toggles
    speedups off to exercise the pure-Python encoder and back on to exercise
    the C encoder, asserting the same concrete outputs in both backends.
    """

    FINITE = ('0.00', '1.0', '10.00', '1.1',
              '1234567890.1234567890', '500', '1.50', '100.500')
    NON_FINITE_TOKEN = {'NaN': 'NaN', 'sNaN': 'NaN',
                        'Infinity': 'Infinity', '-Infinity': '-Infinity'}
    NON_FINITE_KEYS = ('NaN', 'Infinity', '-Infinity')

    def _assert_battery(self):
        # Finite Decimal: full precision and existing trailing zeros via
        # str(value), never routed through float().
        for s in self.FINITE:
            d = Decimal(s)
            self.assertEqual(json.dumps(d, use_decimal=True), s)
            self.assertEqual(json.dumps([d], use_decimal=True), '[' + s + ']')
            self.assertEqual(json.dumps({'v': d}, use_decimal=True),
                             '{"v": ' + s + '}')
            self.assertEqual(json.dumps({d: 'x'}, use_decimal=True),
                             '{"' + s + '": "x"}')

        # Non-finite Decimal values: deny / ignore / allow, at value,
        # nested-value and key positions. sNaN is a value only (Decimal
        # refuses to hash signaling NaNs, so it cannot be a dict key).
        for s, token in self.NON_FINITE_TOKEN.items():
            d = Decimal(s)
            # allow_nan=False is the default.
            self.assertRaises(ValueError, json.dumps, d, use_decimal=True)
            self.assertRaises(ValueError, json.dumps, d, use_decimal=True,
                              allow_nan=False)
            self.assertEqual(json.dumps(d, use_decimal=True, ignore_nan=True),
                             'null')
            self.assertEqual(json.dumps(d, use_decimal=True, allow_nan=True),
                             token)
            # nested values
            self.assertRaises(ValueError, json.dumps, [d], use_decimal=True)
            self.assertRaises(ValueError, json.dumps, {'v': [d]},
                              use_decimal=True)
            self.assertEqual(json.dumps([d], use_decimal=True, ignore_nan=True),
                             '[null]')
            self.assertEqual(json.dumps({'v': [d]}, use_decimal=True,
                                        ignore_nan=True), '{"v": [null]}')
            self.assertEqual(json.dumps([d], use_decimal=True, allow_nan=True),
                             '[' + token + ']')
            self.assertEqual(json.dumps({'v': [d]}, use_decimal=True,
                                        allow_nan=True),
                             '{"v": [' + token + ']}')

        # Non-finite dict keys (sNaN excluded: unhashable).
        for s in self.NON_FINITE_KEYS:
            d = Decimal(s)
            token = self.NON_FINITE_TOKEN[s]
            self.assertRaises(ValueError, json.dumps, {d: 1}, use_decimal=True)
            self.assertRaises(ValueError, json.dumps, {d: 1}, use_decimal=True,
                              allow_nan=False)
            self.assertEqual(json.dumps({d: 1}, use_decimal=True,
                                        ignore_nan=True), '{"null": 1}')
            self.assertEqual(json.dumps({d: 1}, use_decimal=True,
                                        allow_nan=True),
                             '{"' + token + '": 1}')

    @skip_if_speedups_missing
    def test_python_and_c_backends(self):
        from simplejson import encoder as _encoder, scanner as _scanner
        from simplejson._speedups import make_encoder, make_scanner

        # Wiring check: the C extension must be loaded and wired in, not
        # disabled or forced back to pure Python.
        self.assertIs(_encoder.c_make_encoder, make_encoder)
        self.assertIs(_scanner.c_make_scanner, make_scanner)

        # C encoder (default backend).
        self._assert_battery()

        # Pure-Python encoder.
        json._toggle_speedups(False)
        try:
            self.assertIsNone(_encoder.c_make_encoder)
            self._assert_battery()
        finally:
            json._toggle_speedups(True)

        # C encoder restored.
        self.assertIs(_encoder.c_make_encoder, make_encoder)
        self._assert_battery()
