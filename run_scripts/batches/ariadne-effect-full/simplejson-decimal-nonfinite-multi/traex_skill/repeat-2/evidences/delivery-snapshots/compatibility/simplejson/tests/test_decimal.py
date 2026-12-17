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


class TestDecimalNonFinite(TestCase):
    """Non-finite Decimal values follow the allow_nan / ignore_nan policy.

    The tests run against whichever encoder is active, so the C speedup
    path is exercised by the default test run and the pure-Python path by
    ``NoExtensionTestSuite``.
    """

    NON_FINITE = (
        Decimal('NaN'), Decimal('sNaN'),
        Decimal('Infinity'), Decimal('-Infinity'),
    )

    def test_deny_by_default(self):
        for d in self.NON_FINITE:
            self.assertRaises(ValueError, json.dumps, d, use_decimal=True)

    def test_allow_nan_canonical_tokens(self):
        expected = (
            (Decimal('NaN'), 'NaN'),
            (Decimal('sNaN'), 'NaN'),
            (Decimal('Infinity'), 'Infinity'),
            (Decimal('-Infinity'), '-Infinity'),
        )
        for d, token in expected:
            self.assertEqual(
                json.dumps(d, use_decimal=True, allow_nan=True), token)

    def test_ignore_nan_emits_null(self):
        for d in self.NON_FINITE:
            self.assertEqual(
                json.dumps(d, use_decimal=True, ignore_nan=True), 'null')
            # ignore_nan overrides allow_nan
            self.assertEqual(
                json.dumps(d, use_decimal=True, allow_nan=True,
                           ignore_nan=True), 'null')

    def test_nested_containers(self):
        self.assertEqual(
            json.dumps([Decimal('NaN'), Decimal('Infinity')],
                       use_decimal=True, allow_nan=True),
            '[NaN, Infinity]')
        self.assertEqual(
            json.dumps({'a': Decimal('-Infinity')},
                       use_decimal=True, allow_nan=True),
            '{"a": -Infinity}')
        self.assertEqual(
            json.dumps([Decimal('sNaN')], use_decimal=True, ignore_nan=True),
            '[null]')

    def test_decimal_keys_follow_policy(self):
        self.assertRaises(
            ValueError, json.dumps, {Decimal('NaN'): 1}, use_decimal=True)
        self.assertEqual(
            json.dumps({Decimal('NaN'): 1}, use_decimal=True, allow_nan=True),
            '{"NaN": 1}')
        self.assertEqual(
            json.dumps({Decimal('Infinity'): 1}, use_decimal=True,
                       ignore_nan=True),
            '{"null": 1}')

    def test_finite_decimal_preserves_precision(self):
        for d in map(Decimal, TestDecimal.NUMS):
            self.assertEqual(json.dumps(d, use_decimal=True), str(d))


class TestDecimalFinitePrecision(TestCase):
    """Finite Decimal keeps full precision and its existing trailing-zero
    format, and ordinary float behavior is unchanged, across both the C and
    pure-Python encoders."""

    FINITE = (
        (Decimal('1.0'), '1.0'),
        (Decimal('10.00'), '10.00'),
        (Decimal('0.000'), '0.000'),
        (Decimal('1234567890.1234567890'), '1234567890.1234567890'),
        (Decimal('500'), '500'),
    )

    def setUp(self):
        self._had_speedups = json.encoder.c_make_encoder is not None

    def tearDown(self):
        json._toggle_speedups(self._had_speedups)

    def _for_each_encoder(self, check):
        for enabled in (True, False):
            json._toggle_speedups(enabled)
            check()

    def test_finite_decimal_precision(self):
        def check():
            for d, expected in self.FINITE:
                self.assertEqual(json.dumps(d, use_decimal=True), expected)
                self.assertEqual(
                    json.dumps([d, {'k': d}], use_decimal=True),
                    '[%s, {"k": %s}]' % (expected, expected))
        self._for_each_encoder(check)

    def test_float_behavior_unchanged(self):
        def check():
            self.assertEqual(json.dumps(3.5), '3.5')
            self.assertEqual(json.dumps(float('inf'), allow_nan=True),
                             'Infinity')
            self.assertEqual(json.dumps(float('-inf'), allow_nan=True),
                             '-Infinity')
            self.assertEqual(json.dumps(float('nan'), allow_nan=True), 'NaN')
            self.assertEqual(json.dumps(float('inf'), ignore_nan=True),
                             'null')
            self.assertRaises(ValueError, json.dumps, float('inf'))
        self._for_each_encoder(check)
