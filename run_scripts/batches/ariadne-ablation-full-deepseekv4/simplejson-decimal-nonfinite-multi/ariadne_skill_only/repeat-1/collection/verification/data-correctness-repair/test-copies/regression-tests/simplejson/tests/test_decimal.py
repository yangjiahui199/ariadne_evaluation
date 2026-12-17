import decimal
from decimal import Decimal
from unittest import TestCase
from simplejson.compat import StringIO, reload_module

import simplejson as json

class TestDecimal(TestCase):
    NUMS = "1.0", "10.00", "1.1", "1234567890.1234567890", "500", "1.50", "2.500"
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

    def test_decimal_trailing_zeros_preserved(self):
        # Finite decimals keep their exact str() on both backends, so
        # precision and trailing zeros (and any sign) are unchanged.
        for s in ('1.50', '10.00', '1.0', '2.500', '0.0', '-0.00'):
            self.assertEqual(self.dumps(Decimal(s), use_decimal=True), s)

    def test_float_behavior_unchanged(self):
        # Decimal handling must not drift ordinary float formatting or
        # the allow_nan / ignore_nan policy.
        self.assertEqual(self.dumps(1.5), '1.5')
        self.assertEqual(self.dumps(2.0), '2.0')
        for f in (float('nan'), float('inf'), float('-inf')):
            self.assertRaises(ValueError, json.dumps, f, allow_nan=False)
            self.assertEqual(self.dumps(f, ignore_nan=True), 'null')
        self.assertEqual(self.dumps(float('nan'), allow_nan=True), 'NaN')
        self.assertEqual(self.dumps(float('inf'), allow_nan=True), 'Infinity')
        self.assertEqual(self.dumps(float('-inf'), allow_nan=True), '-Infinity')

    def test_dumps_consistent_across_encoders(self):
        # simplejson.dumps must emit identical, policy-correct Decimal
        # output from the pure-Python encoder and the C accelerator.
        # The toggle is test-local and always restored; the source never
        # disables the C encoder or forces a fallback.
        from simplejson import encoder as _encoder

        nonfinite = [
            ('NaN', 'NaN'),
            ('sNaN', 'NaN'),
            ('Infinity', 'Infinity'),
            ('-Infinity', '-Infinity'),
        ]
        finite = ('0.00', '1.50', '10.00', '1234567890.1234567890')

        def snapshots():
            out = []
            for s, token in nonfinite:
                d = Decimal(s)
                try:
                    json.dumps(d, use_decimal=True, allow_nan=False)
                    out.append(('deny', s, 'no-error'))
                except ValueError:
                    out.append(('deny', s, 'ValueError'))
                out.append(('ignore', s,
                            json.dumps(d, use_decimal=True, ignore_nan=True)))
                out.append(('allow', s,
                            json.dumps(d, use_decimal=True, allow_nan=True)))
            for s in finite:
                out.append(('finite', s,
                            json.dumps(Decimal(s), use_decimal=True)))
            return out

        had_speedups = _encoder.c_make_encoder is not None
        try:
            json._toggle_speedups(False)
            pure = snapshots()
            json._toggle_speedups(True)
            fast = snapshots()
        finally:
            json._toggle_speedups(had_speedups)

        # Both backends agree on every case.
        self.assertEqual(pure, fast)

        # Explicit expectations so a regression can't hide behind an
        # empty/equal diff.
        for s, token in nonfinite:
            self.assertIn(('deny', s, 'ValueError'), pure)
            self.assertIn(('ignore', s, 'null'), pure)
            self.assertIn(('allow', s, token), pure)
        for s in finite:
            self.assertIn(('finite', s, s), pure)

    def test_decimal_degenerates_allow(self):
        # Non-finite decimals serialize to the same canonical tokens as
        # floats when allow_nan=True.  sNaN has no float counterpart and
        # is normalized to NaN.
        specials = [
            (Decimal('NaN'), 'NaN'),
            (Decimal('sNaN'), 'NaN'),
            (Decimal('Infinity'), 'Infinity'),
            (Decimal('-Infinity'), '-Infinity'),
        ]
        for d, token in specials:
            self.assertEqual(
                self.dumps(d, use_decimal=True, allow_nan=True), token)

    def test_decimal_degenerates_ignore(self):
        for d in map(Decimal, ('NaN', 'sNaN', 'Infinity', '-Infinity')):
            self.assertEqual(
                self.dumps(d, use_decimal=True, ignore_nan=True), 'null')

    def test_decimal_degenerates_deny(self):
        for d in map(Decimal, ('NaN', 'sNaN', 'Infinity', '-Infinity')):
            self.assertRaises(
                ValueError, json.dumps, d, use_decimal=True, allow_nan=False)

    def test_decimal_degenerates_in_collections(self):
        # Exercise the list, dict-value, and dict-key Decimal branches.
        self.assertEqual(
            self.dumps(
                [Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity'),
                 Decimal('-Infinity')],
                use_decimal=True, ignore_nan=True),
            '[null, null, null, null]')
        self.assertEqual(
            self.dumps(
                {'a': Decimal('NaN'), 'b': Decimal('sNaN'),
                 'c': Decimal('Infinity'), 'd': Decimal('-Infinity')},
                use_decimal=True, ignore_nan=True),
            '{"a": null, "b": null, "c": null, "d": null}')
        self.assertEqual(
            self.dumps(
                {Decimal('NaN'): Decimal('-Infinity')},
                use_decimal=True, allow_nan=True),
            '{"NaN": -Infinity}')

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
