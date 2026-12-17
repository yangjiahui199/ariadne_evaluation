import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module
from simplejson.tests._helpers import skip_if_speedups_missing

import simplejson as json

class TestDecimal(TestCase):
    # "0.00" is a finite Decimal whose trailing zeros must survive an
    # exact Decimal path; float(Decimal("0.00")) would collapse it to
    # "0.0", so it also guards against any accidental float conversion.
    NUMS = "1.0", "10.00", "0.00", "1.1", "1.10", "1234567890.1234567890", "500"
    # sNaN has no JSON token of its own; it must serialize as NaN.
    NONFINITE = "NaN", "sNaN", "Infinity", "-Infinity"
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

    def test_decimal_nonfinite_allow(self):
        # allow_nan=True: non-finite Decimals serialize to the canonical
        # JSON special tokens; sNaN maps to NaN.
        for s, token in (("NaN", "NaN"), ("sNaN", "NaN"),
                         ("Infinity", "Infinity"), ("-Infinity", "-Infinity")):
            self.assertEqual(
                self.dumps(Decimal(s), use_decimal=True, allow_nan=True),
                token)

    def test_decimal_nonfinite_ignore(self):
        # ignore_nan=True overrides allow_nan and outputs null.
        for s in self.NONFINITE:
            self.assertEqual(
                self.dumps(Decimal(s), use_decimal=True, ignore_nan=True),
                'null')

    def test_decimal_nonfinite_deny(self):
        # Default (allow_nan=False) and explicit allow_nan=False both
        # reject non-finite Decimals.
        for s in self.NONFINITE:
            self.assertRaises(
                ValueError, self.dumps, Decimal(s), use_decimal=True)
            self.assertRaises(
                ValueError, self.dumps, Decimal(s), use_decimal=True,
                allow_nan=False)

    def test_decimal_nonfinite_key(self):
        # Non-finite Decimals used as dict keys follow the same policy.
        # sNaN is omitted: Decimal raises TypeError when hashing a
        # signaling NaN, so it cannot appear as a dict key at all and is
        # only exercised at value position above.
        for s, token in (("NaN", "NaN"),
                         ("Infinity", "Infinity"), ("-Infinity", "-Infinity")):
            d = Decimal(s)
            self.assertRaises(
                ValueError, self.dumps, {d: 1}, use_decimal=True)
            self.assertRaises(
                ValueError, self.dumps, {d: 1}, use_decimal=True,
                allow_nan=False)
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                '{"null": 1}')
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, allow_nan=True),
                '{"%s": 1}' % token)

    def test_decimal_finite_policy_neutral(self):
        # allow_nan/ignore_nan must not change finite Decimal output,
        # which preserves full precision including trailing zeros.
        for s in self.NUMS:
            d = Decimal(s)
            self.assertEqual(self.dumps(d, use_decimal=True), str(d))
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), str(d))
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), str(d))

    def test_decimal_float_no_drift(self):
        # REQ-4 / AC-10: applying the Decimal policy must not change
        # ordinary float encoding. use_decimal must not affect float
        # output for either finite or non-finite values, in both backends.
        for f in (1.0, 1.1, 2.5e10, -0.5, 1e100):
            self.assertEqual(self.dumps(f, use_decimal=True), repr(f))
            self.assertEqual(self.dumps(f, use_decimal=False), repr(f))
        for f, token in ((float('nan'), 'NaN'),
                         (float('inf'), 'Infinity'),
                         (float('-inf'), '-Infinity')):
            for use_decimal in (True, False):
                self.assertEqual(
                    self.dumps(f, use_decimal=use_decimal, allow_nan=True),
                    token)
                self.assertEqual(
                    self.dumps(f, use_decimal=use_decimal, ignore_nan=True),
                    'null')
                self.assertRaises(
                    ValueError, self.dumps, f, use_decimal=use_decimal)

    def test_decimal_nonfinite_nested(self):
        # AC-8: non-finite Decimals nested inside lists and dicts follow
        # the same three-state policy as top-level values, including the
        # sNaN -> NaN mapping at value positions.
        cases = [
            ([Decimal('NaN')], '[NaN]', '[null]'),
            ([Decimal('Infinity'), Decimal('-Infinity')],
             '[Infinity, -Infinity]', '[null, null]'),
            ({'a': [Decimal('NaN')]}, '{"a": [NaN]}', '{"a": [null]}'),
            ({'a': {'b': Decimal('sNaN')}},
             '{"a": {"b": NaN}}', '{"a": {"b": null}}'),
            ({'a': [Decimal('sNaN'), Decimal('-Infinity')]},
             '{"a": [NaN, -Infinity]}', '{"a": [null, null]}'),
        ]
        for obj, allow, ignore in cases:
            self.assertEqual(
                self.dumps(obj, use_decimal=True, allow_nan=True), allow)
            self.assertEqual(
                self.dumps(obj, use_decimal=True, ignore_nan=True), ignore)
            self.assertRaises(
                ValueError, self.dumps, obj, use_decimal=True)
            self.assertRaises(
                ValueError, self.dumps, obj, use_decimal=True,
                allow_nan=False)

    @skip_if_speedups_missing
    def test_decimal_c_speedups_wiring(self):
        # AC-9: with the C extension available, the default encode path
        # must stay wired to _speedups.make_encoder and must not be
        # force-fallen back to the pure-Python backend.
        import simplejson.encoder
        from simplejson import _speedups
        self.assertIsNotNone(simplejson.encoder.c_make_encoder)
        self.assertIs(simplejson.encoder.c_make_encoder,
                      _speedups.make_encoder)
        # The wired default path still encodes finite Decimals with full
        # precision; the non-finite policy is covered by the tests above.
        self.assertEqual(self.dumps(Decimal('1.00'), use_decimal=True),
                         '1.00')

    @skip_if_speedups_missing
    def test_decimal_pure_python_backend(self):
        # REQ-3 / AC-11: explicitly exercise the pure-Python encoder. In
        # the C-path suite this toggles the speedups off, asserts the
        # pure-Python path is active, verifies the same Decimal matrix,
        # then restores the C wiring. In the NoExtensionTestSuite run
        # c_make_encoder is already None (so this test is skipped) while
        # the rest of the Decimal suite covers the pure-Python backend.
        from simplejson import encoder
        json._toggle_speedups(False)
        try:
            self.assertIsNone(encoder.c_make_encoder)
            # Finite precision including existing trailing zeros.
            for s in self.NUMS:
                self.assertEqual(self.dumps(Decimal(s), use_decimal=True), s)
            # Non-finite tri-state (sNaN -> NaN).
            for s, token in (("NaN", "NaN"), ("sNaN", "NaN"),
                             ("Infinity", "Infinity"),
                             ("-Infinity", "-Infinity")):
                self.assertEqual(
                    self.dumps(Decimal(s), use_decimal=True, allow_nan=True),
                    token)
                self.assertEqual(
                    self.dumps(Decimal(s), use_decimal=True, ignore_nan=True),
                    'null')
                self.assertRaises(
                    ValueError, self.dumps, Decimal(s), use_decimal=True)
            # Nested values and dict keys follow the same policy.
            obj = [Decimal('NaN'), {Decimal('1.00'): 1}]
            self.assertEqual(
                self.dumps(obj, use_decimal=True, allow_nan=True),
                '[NaN, {"1.00": 1}]')
            self.assertEqual(
                self.dumps(obj, use_decimal=True, ignore_nan=True),
                '[null, {"1.00": 1}]')
            self.assertRaises(
                ValueError, self.dumps, obj, use_decimal=True)
        finally:
            json._toggle_speedups(True)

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
