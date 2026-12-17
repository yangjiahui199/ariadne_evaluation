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

    def _each_backend(self, fn):
        # Exercise both the C-accelerated encoder (when built) and the
        # pure-Python fallback so the non-finite Decimal policy is
        # verified to be identical across backends.
        for enabled in (True, False):
            json._toggle_speedups(enabled)
            try:
                fn()
            finally:
                json._toggle_speedups(True)

    def test_decimal_nonfinite_allow(self):
        cases = (
            (Decimal('NaN'), 'NaN'),
            (Decimal('sNaN'), 'NaN'),
            (Decimal('Infinity'), 'Infinity'),
            (Decimal('-Infinity'), '-Infinity'),
        )
        def check():
            for d, expected in cases:
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True),
                    expected)
        self._each_backend(check)

    def test_decimal_nonfinite_ignore(self):
        values = (Decimal('NaN'), Decimal('sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity'))
        def check():
            for d in values:
                self.assertEqual(
                    self.dumps(d, use_decimal=True, ignore_nan=True),
                    'null')
                # ignore_nan overrides allow_nan
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True,
                               ignore_nan=True),
                    'null')
        self._each_backend(check)

    def test_decimal_nonfinite_deny(self):
        values = (Decimal('NaN'), Decimal('sNaN'),
                  Decimal('Infinity'), Decimal('-Infinity'))
        def check():
            for d in values:
                self.assertRaises(ValueError, self.dumps, d,
                                  use_decimal=True, allow_nan=False)
                # allow_nan defaults to False
                self.assertRaises(ValueError, self.dumps, d,
                                  use_decimal=True)
        self._each_backend(check)

    def test_decimal_nonfinite_matches_float(self):
        pairs = (
            (Decimal('NaN'), float('nan')),
            (Decimal('sNaN'), float('nan')),
            (Decimal('Infinity'), float('inf')),
            (Decimal('-Infinity'), float('-inf')),
        )
        def check():
            for d, f in pairs:
                self.assertEqual(
                    self.dumps(d, use_decimal=True, allow_nan=True),
                    self.dumps(f, allow_nan=True))
                self.assertEqual(
                    self.dumps(d, use_decimal=True, ignore_nan=True),
                    self.dumps(f, ignore_nan=True))
        self._each_backend(check)

    def test_decimal_nonfinite_containers(self):
        def check():
            self.assertEqual(
                self.dumps([Decimal('NaN'), Decimal('Infinity'),
                            Decimal('-Infinity')],
                           use_decimal=True, allow_nan=True),
                '[NaN, Infinity, -Infinity]')
            self.assertEqual(
                self.dumps({'v': Decimal('NaN')},
                           use_decimal=True, allow_nan=True),
                '{"v": NaN}')
            self.assertEqual(
                self.dumps({Decimal('Infinity'): 1},
                           use_decimal=True, allow_nan=True),
                '{"Infinity": 1}')
            self.assertEqual(
                self.dumps([Decimal('sNaN')],
                           use_decimal=True, ignore_nan=True),
                '[null]')
            # Non-finite Decimal nested in a deeper compound structure.
            self.assertEqual(
                self.dumps({'a': [{'b': Decimal('Infinity')}]},
                           use_decimal=True, allow_nan=True),
                '{"a": [{"b": Infinity}]}')
        self._each_backend(check)
