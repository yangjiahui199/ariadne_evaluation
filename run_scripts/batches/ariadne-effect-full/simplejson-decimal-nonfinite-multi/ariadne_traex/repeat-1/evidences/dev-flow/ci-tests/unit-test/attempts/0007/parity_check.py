"""Cross-backend parity check for Decimal serialization.

Runs the same Decimal / float cases through the C encoder (speedups on)
and the pure-Python encoder (_toggle_speedups(False)) and asserts the
outputs and exceptions are identical.
"""
from decimal import Decimal
import simplejson as json
import simplejson.encoder


def run_backend(enabled):
    json._toggle_speedups(enabled)
    assert (simplejson.encoder.c_make_encoder is not None) == enabled

    results = {}

    # Non-finite three-state (scalar, list element, dict value).
    for s in ('NaN', 'sNaN', 'Infinity', '+Infinity', '-Infinity'):
        d = Decimal(s)
        for ctx, obj in (('scalar', d), ('list', [d]), ('dict', {'x': d})):
            key = (ctx, s)
            results[(key, 'allow')] = json.dumps(obj, use_decimal=True, allow_nan=True)
            results[(key, 'ignore')] = json.dumps(obj, use_decimal=True, ignore_nan=True)
            try:
                json.dumps(obj, use_decimal=True)
                results[(key, 'deny')] = 'NO-ERROR'
            except ValueError:
                results[(key, 'deny')] = 'ValueError'

    # Non-finite dict keys (sNaN is unhashable, excluded).
    for s in ('NaN', 'Infinity', '+Infinity', '-Infinity'):
        d = Decimal(s)
        results[('key', s, 'allow')] = json.dumps({d: 1}, use_decimal=True, allow_nan=True)
        results[('key', s, 'ignore')] = json.dumps({d: 1}, use_decimal=True, ignore_nan=True)
        try:
            json.dumps({d: 1}, use_decimal=True)
            results[('key', s, 'deny')] = 'NO-ERROR'
        except ValueError:
            results[('key', s, 'deny')] = 'ValueError'

    # Finite precision / trailing zeros (scalar, list, dict value, dict key).
    for s in ('0.00', '1.50', '1.100', '-0', '-1.5',
              '1234567890.1234567890', '1E+3'):
        d = Decimal(s)
        results[('finite', s, 'scalar')] = json.dumps(d, use_decimal=True)
        results[('finite', s, 'list')] = json.dumps([d], use_decimal=True)
        results[('finite', s, 'dict')] = json.dumps({'x': d}, use_decimal=True)
        results[('finite', s, 'key')] = json.dumps({d: d}, use_decimal=True)

    # Float behavior must not drift.
    results[('float', '1.5')] = json.dumps(1.5)
    results[('float', '2.5e300')] = json.dumps(2.5e300)
    for f, name in ((float('inf'), 'inf'), (float('-inf'), '-inf'), (float('nan'), 'nan')):
        results[('float', name, 'allow')] = json.dumps(f, allow_nan=True)
        results[('float', name, 'ignore')] = json.dumps(f, ignore_nan=True)
        try:
            json.dumps(f)
            results[('float', name, 'deny')] = 'NO-ERROR'
        except ValueError:
            results[('float', name, 'deny')] = 'ValueError'

    return results


c_results = run_backend(True)
py_results = run_backend(False)

# Restore the default (speedups on) state.
json._toggle_speedups(True)

assert c_results == py_results, (
    "C and pure-Python backends disagree:\n"
    + "\n".join(
        "%r: C=%r pure=%r" % (k, c_results[k], py_results[k])
        for k in sorted(set(c_results) | set(py_results))
        if c_results.get(k) != py_results.get(k)
    )
)

print("parity OK: %d cases identical across C and pure-Python backends"
      % len(c_results))
