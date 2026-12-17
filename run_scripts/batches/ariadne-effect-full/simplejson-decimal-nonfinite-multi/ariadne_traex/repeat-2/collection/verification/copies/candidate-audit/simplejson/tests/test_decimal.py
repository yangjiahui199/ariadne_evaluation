import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module

import simplejson as json

class TestDecimal(TestCase):
    NUMS = ("1.0", "10.00", "1.1", "1.2300", "0.00",
            "1234567890.1234567890", "500")
    NON_FINITE = "NaN", "sNaN", "Infinity", "-Infinity"
    # Canonical JSON token emitted for each non-finite Decimal when
    # allow_nan=True (sNaN is normalized to NaN).
    NON_FINITE_TOKEN = {
        "NaN": "NaN",
        "sNaN": "NaN",
        "Infinity": "Infinity",
        "-Infinity": "-Infinity",
    }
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

    def test_decimal_non_finite_allow_nan(self):
        for name in self.NON_FINITE:
            d = Decimal(name)
            token = self.NON_FINITE_TOKEN[name]
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), token)
            self.assertEqual(
                self.dumps([d], use_decimal=True, allow_nan=True),
                '[' + token + ']')
            self.assertEqual(
                self.dumps({'v': d}, use_decimal=True, allow_nan=True),
                '{"v": ' + token + '}')

    def test_decimal_non_finite_ignore_nan(self):
        for name in self.NON_FINITE:
            d = Decimal(name)
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')
            self.assertEqual(
                self.dumps([d], use_decimal=True, ignore_nan=True),
                '[null]')
            self.assertEqual(
                self.dumps({'v': d}, use_decimal=True, ignore_nan=True),
                '{"v": null}')

    def test_decimal_non_finite_deny(self):
        # sNaN must raise ValueError here, never decimal.InvalidOperation.
        for name in self.NON_FINITE:
            d = Decimal(name)
            self.assertRaises(
                ValueError, self.dumps, d, use_decimal=True, allow_nan=False)
            self.assertRaises(
                ValueError, self.dumps, [d], use_decimal=True,
                allow_nan=False)
            self.assertRaises(
                ValueError, self.dumps, {'v': d}, use_decimal=True,
                allow_nan=False)

    def test_decimal_non_finite_keys(self):
        for name in self.NON_FINITE:
            d = Decimal(name)
            if name == 'sNaN':
                # Decimal('sNaN') is unhashable (hash() raises TypeError), so
                # it can never be used as a dict key; the key path for sNaN
                # is unreachable and its canonical token is covered by 'NaN'.
                continue
            token = self.NON_FINITE_TOKEN[name]
            # allow_nan=True serializes the canonical token as the key.
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, allow_nan=True),
                '{"' + token + '": 1}')
            # ignore_nan=True overrides allow_nan and emits null as the key.
            self.assertEqual(
                self.dumps({d: 1}, use_decimal=True, ignore_nan=True),
                '{"null": 1}')
            # allow_nan=False rejects non-finite keys.
            self.assertRaises(
                ValueError, self.dumps, {d: 1}, use_decimal=True,
                allow_nan=False)

    def test_decimal_float_no_drift(self):
        # Decimal changes must not alter plain float encoding (AC-5).
        for f in (1.5, 2.0, 0.0, -3.25):
            self.assertEqual(self.dumps(f), repr(f))
        # Non-finite floats keep the pre-existing float policy.
        for f in (float('inf'), float('-inf'), float('nan')):
            self.assertRaises(ValueError, self.dumps, f)
            self.assertEqual(self.dumps(f, ignore_nan=True), 'null')
        self.assertEqual(self.dumps(float('inf'), allow_nan=True), 'Infinity')
        self.assertEqual(self.dumps(float('-inf'), allow_nan=True), '-Infinity')
        self.assertEqual(self.dumps(float('nan'), allow_nan=True), 'NaN')

    def test_decimal_backend_consistency(self):
        # C and pure-Python encoders must agree byte-for-byte (AC-6).
        import simplejson.encoder

        # (obj, kwargs) pairs whose serialized output must be identical across
        # the C and pure-Python backends: finite Decimals (top level, list,
        # dict value, and dict key), non-finite Decimals under allow_nan /
        # ignore_nan (top level, list, dict value, and dict key), and ordinary
        # floats.
        cases = []
        for d in map(Decimal, self.NUMS):
            cases.append((d, {}))
            cases.append(([d], {}))
            cases.append(({'v': d}, {}))
            cases.append(({d: 1}, {}))
        for name in self.NON_FINITE:
            d = Decimal(name)
            for kw in ({'allow_nan': True}, {'ignore_nan': True}):
                cases.append((d, kw))
                cases.append(([d], kw))
                cases.append(({'v': d}, kw))
                if name != 'sNaN':  # unhashable, cannot be a dict key
                    cases.append(({d: 1}, kw))
        for f in (1.5, 2.0, 0.0, -3.25):
            cases.append((f, {}))
        cases.append((float('inf'), {'allow_nan': True}))
        cases.append((float('-inf'), {'allow_nan': True}))
        cases.append((float('nan'), {'allow_nan': True}))

        c_res = [json.dumps(obj, use_decimal=True, **kw) for obj, kw in cases]
        was_enabled = simplejson.encoder.c_make_encoder is not None
        try:
            json._toggle_speedups(False)
            py_res = [json.dumps(obj, use_decimal=True, **kw)
                      for obj, kw in cases]
        finally:
            json._toggle_speedups(was_enabled)
        self.assertEqual(py_res, c_res)

        # The deny policy (allow_nan=False, the default) must raise ValueError
        # on both backends for values, nested values, and keys alike.
        def check_deny(obj):
            self.assertRaises(ValueError, json.dumps, obj, use_decimal=True)

        for name in self.NON_FINITE:
            d = Decimal(name)
            check_deny(d)
            check_deny([d])
            check_deny({'v': d})
            if name != 'sNaN':  # unhashable, cannot be a dict key
                check_deny({d: 1})
        was_enabled = simplejson.encoder.c_make_encoder is not None
        try:
            json._toggle_speedups(False)
            for name in self.NON_FINITE:
                d = Decimal(name)
                check_deny(d)
                check_deny([d])
                check_deny({'v': d})
                if name != 'sNaN':
                    check_deny({d: 1})
        finally:
            json._toggle_speedups(was_enabled)

    def test_decimal_reload(self):
        # Simulate a subinterpreter that reloads the Python modules but not
        # the C code https://github.com/simplejson/simplejson/issues/34
        global Decimal
        Decimal = reload_module(decimal).Decimal
        import simplejson.encoder
        simplejson.encoder.Decimal = Decimal
        self.test_decimal_roundtrip()
