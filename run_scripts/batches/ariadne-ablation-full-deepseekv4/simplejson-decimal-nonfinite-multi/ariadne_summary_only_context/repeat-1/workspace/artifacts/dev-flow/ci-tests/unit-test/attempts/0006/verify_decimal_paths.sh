#!/usr/bin/env bash
# Local verification runner for REQ-1/REQ-2/REQ-3 (attempt 0006).
# Covers C accelerated (make_encoder) and pure-Python (encoder.py) paths.
set -u
ROOT="$(cd "$(dirname "$0")/../../../../../.." && pwd)"
cd "$ROOT"
OUT="artifacts/dev-flow/ci-tests/unit-test/attempts/0006"
mkdir -p "$OUT"
V="$OUT/verify_decimal_paths.py"

echo "=== REQ-3 wiring check (C path default) ==="
python3 - "$OUT" <<'PY'
import sys, simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
out = sys.argv[1]
with open(out + "/wiring_check.log", "w") as f:
    print("c_make_encoder is make_encoder:", simplejson.encoder.c_make_encoder is make_encoder, file=f)
    print("c_make_scanner is make_scanner:", simplejson.scanner.c_make_scanner is make_scanner, file=f)
    print("c_make_encoder is not None:", make_encoder is not None, file=f)
    assert simplejson.encoder.c_make_encoder is make_encoder
    assert simplejson.scanner.c_make_scanner is make_scanner
    print("WIRING_OK", file=f)
PY
WIRING_EXIT=$?
echo "WIRING_EXIT_CODE=$WIRING_EXIT"

echo "=== REQ-1 test_decimal (C path) ==="
python3 -m unittest simplejson.tests.test_decimal -v > "$OUT/test_decimal_c.log" 2>&1
DECIMAL_C_EXIT=$?
echo "TEST_DECIMAL_C_EXIT_CODE=$DECIMAL_C_EXIT"

echo "=== REQ-2 test_float (C path) ==="
python3 -m unittest simplejson.tests.test_float -v > "$OUT/test_float_c.log" 2>&1
FLOAT_C_EXIT=$?
echo "TEST_FLOAT_C_EXIT_CODE=$FLOAT_C_EXIT"

echo "=== REQ-2/REQ-3 parity: C path ==="
PYTHONPATH=. python3 "$V" > "$OUT/parity_check_c.log" 2>&1
PARITY_C_EXIT=$?
echo "PARITY_C_EXIT_CODE=$PARITY_C_EXIT"

echo "=== REQ-2/REQ-3 parity: pure-Python path ==="
PYTHONPATH=. python3 "$V" --pure > "$OUT/parity_check_py.log" 2>&1
PARITY_PY_EXIT=$?
echo "PARITY_PY_EXIT_CODE=$PARITY_PY_EXIT"

echo "=== REQ-3 pure-Python path (toggle_speedups(False)) ==="
python3 - <<'PY' > "$OUT/purepy_tests.log" 2>&1
import simplejson
simplejson._toggle_speedups(False)
import simplejson.encoder, simplejson.scanner
assert simplejson.encoder.c_make_encoder is None, "pure-Python path not active"
import unittest
from simplejson.tests.test_decimal import TestDecimal
from simplejson.tests.test_float import TestFloat
loader = unittest.TestLoader()
suite = unittest.TestSuite()
suite.addTests(loader.loadTestsFromTestCase(TestDecimal))
suite.addTests(loader.loadTestsFromTestCase(TestFloat))
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
PY
PUREPY_EXIT=$?
echo "PUREPY_EXIT_CODE=$PUREPY_EXIT"

echo "=== REQ-3 full suite both backends (_cibw_runner) ==="
python3 -m simplejson.tests._cibw_runner . > "$OUT/cibw_runner.log" 2>&1
CIBW_EXIT=$?
echo "CIBW_EXIT_CODE=$CIBW_EXIT"

echo "=== local_verification full suite (unittest discover) ==="
python3 -m unittest discover -s simplejson/tests > "$OUT/unittest_discover.log" 2>&1
DISCOVER_EXIT=$?
echo "DISCOVER_EXIT_CODE=$DISCOVER_EXIT"

echo "=== SUMMARY ==="
echo "WIRING_EXIT_CODE=$WIRING_EXIT"
echo "TEST_DECIMAL_C_EXIT_CODE=$DECIMAL_C_EXIT"
echo "TEST_FLOAT_C_EXIT_CODE=$FLOAT_C_EXIT"
echo "PARITY_C_EXIT_CODE=$PARITY_C_EXIT"
echo "PARITY_PY_EXIT_CODE=$PARITY_PY_EXIT"
echo "PUREPY_EXIT_CODE=$PUREPY_EXIT"
echo "CIBW_EXIT_CODE=$CIBW_EXIT"
echo "DISCOVER_EXIT_CODE=$DISCOVER_EXIT"

OVERALL=0
for c in "$WIRING_EXIT" "$DECIMAL_C_EXIT" "$FLOAT_C_EXIT" "$PARITY_C_EXIT" "$PARITY_PY_EXIT" "$PUREPY_EXIT" "$CIBW_EXIT" "$DISCOVER_EXIT"; do
  if [ "$c" -ne 0 ]; then OVERALL=1; fi
done
echo "OVERALL_EXIT_CODE=$OVERALL"
exit $OVERALL