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

    def _assert_both_encoders(self, func):
        # Exercise func() on both the default C-accelerated encoder and the
        # pure-Python encoder. Speedups are restored to their prior state so
        # a run under NoExtensionTestSuite (which disables speedups for its
        # whole pure-Python pass) is not disturbed.
        was_enabled = json.encoder.c_make_encoder is not None
        func()
        json._toggle_speedups(False)
        try:
            func()
        finally:
            json._toggle_speedups(was_enabled)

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
        def check():
            for d, expected in [
                    (Decimal('NaN'), 'NaN'),
                    (Decimal('sNaN'), 'NaN'),
                    (Decimal('Infinity'), 'Infinity'),
                    (Decimal('-Infinity'), '-Infinity')]:
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True),
                    expected)
        self._assert_both_encoders(check)

    def test_decimal_nan_ignore(self):
        def check():
            for d in [Decimal('NaN'), Decimal('sNaN'),
                      Decimal('Infinity'), Decimal('-Infinity')]:
                self.assertEqual(
                    self.dumps(d, use_decimal=True, ignore_nan=True), 'null')
        self._assert_both_encoders(check)

    def test_decimal_nan_deny(self):
        def check():
            for d in [Decimal('NaN'), Decimal('sNaN'),
                      Decimal('Infinity'), Decimal('-Infinity')]:
                self.assertRaises(
                    ValueError, json.dumps, d, use_decimal=True,
                    allow_nan=False)
                # allow_nan defaults to False
                self.assertRaises(
                    ValueError, json.dumps, d, use_decimal=True)
        self._assert_both_encoders(check)

    def test_decimal_nan_key(self):
        # sNaN is excluded from the key tests: signaling NaN is unhashable
        # in Python, so it can never appear as a dict key. Its normalization
        # to NaN is exercised at the value position above.
        def check():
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
        self._assert_both_encoders(check)

    def test_decimal_nan_nested(self):
        # Non-finite Decimal values nested inside list/dict structures at
        # arbitrary depth follow the same policy as top-level values, with
        # sNaN normalized to NaN.
        def check():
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
                    self.dumps(obj, use_decimal=True, allow_nan=True),
                    expected)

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
                    self.dumps(obj, use_decimal=True, ignore_nan=True),
                    expected)

            for obj in [[nan], [snan], [inf], [neginf],
                        {'a': [inf]}, {'b': snan},
                        [{'x': [neginf, snan]}, nan]]:
                self.assertRaises(
                    ValueError, json.dumps, obj,
                    use_decimal=True, allow_nan=False)
                # allow_nan defaults to False
                self.assertRaises(
                    ValueError, json.dumps, obj, use_decimal=True)
        self._assert_both_encoders(check)

    def test_decimal_precision(self):
        def check():
            for d in map(Decimal, [
                    '1.0', '10.00', '1.1',
                    '1234567890.1234567890', '500',
                    '12345678901234567890.12345678901234567890']):
                self.assertEqual(self.dumps(d, use_decimal=True), str(d))
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True),
                    str(d))
        self._assert_both_encoders(check)

    TRAILING_ZERO_NUMS = ('1.0', '10.00', '0.000', '1.2300', '1E+2')

    def test_decimal_trailing_zero(self):
        # Finite Decimal values keep their full precision and existing
        # trailing-zero / scientific-notation format (output == str(d)) at
        # the value, key and nested value positions, on both encoder paths.
        def check():
            for d in map(Decimal, self.TRAILING_ZERO_NUMS):
                s = str(d)
                # value position
                self.assertEqual(self.dumps(d, use_decimal=True), s)
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True), s)
                # key position
                self.assertEqual(
                    self.dumps({d: d}, use_decimal=True),
                    '{"%s": %s}' % (s, s))
                # nested value position (list and dict)
                self.assertEqual(
                    self.dumps([d], use_decimal=True), '[%s]' % s)
                self.assertEqual(
                    self.dumps({'k': [{'v': d}]}, use_decimal=True),
                    '{"k": [{"v": %s}]}' % s)
        self._assert_both_encoders(check)

    def test_float_no_drift(self):
        # Ordinary float encoding is unchanged by the Decimal work: finite
        # floats use repr, and non-finite floats keep the baseline
        # allow_nan / ignore_nan behavior, at the value, key and nested
        # value positions, on both encoder paths.
        def check():
            for f in [0.0, -0.0, 1.5, -2.25, 3.141592653589793,
                      1e-7, 1e308, 1617161771.7650001]:
                self.assertEqual(self.dumps(f), repr(f))
                self.assertEqual(self.dumps([f]), '[%s]' % repr(f))
                self.assertEqual(
                    self.dumps({f: f}), '{"%s": %s}' % (repr(f), repr(f)))
            for f, token in [(float('nan'), 'NaN'),
                             (float('inf'), 'Infinity'),
                             (float('-inf'), '-Infinity')]:
                self.assertEqual(self.dumps(f, allow_nan=True), token)
                self.assertEqual(self.dumps(f, ignore_nan=True), 'null')
                self.assertRaises(ValueError, json.dumps, f, allow_nan=False)
                self.assertRaises(ValueError, json.dumps, f)
                # key position
                self.assertEqual(
                    self.dumps({f: 1}, allow_nan=True), '{"%s": 1}' % token)
                self.assertEqual(
                    self.dumps({f: 1}, ignore_nan=True), '{"null": 1}')
                self.assertRaises(ValueError, json.dumps, {f: 1},
                                  allow_nan=False)
                self.assertRaises(ValueError, json.dumps, {f: 1})
            # nested non-finite floats
            self.assertEqual(
                self.dumps([float('nan'), float('inf'), float('-inf')],
                           allow_nan=True),
                '[NaN, Infinity, -Infinity]')
            self.assertEqual(
                self.dumps({'a': [float('inf'), float('-inf')]},
                           ignore_nan=True),
                '{"a": [null, null]}')
            self.assertRaises(
                ValueError, json.dumps, {'a': [float('nan')]})
        self._assert_both_encoders(check)
