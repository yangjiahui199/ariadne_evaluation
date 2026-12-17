"""Run test_decimal + test_float with the pure-Python backend (encoder path).

Toggles speedups off so simplejson.encoder.c_make_encoder is None, then runs
unittest for the two modules that exercise this change, asserting that the
pure-Python encoder path is active before running.
"""
import sys
import unittest

import simplejson
import simplejson.encoder

simplejson._toggle_speedups(False)

if simplejson.encoder.c_make_encoder is not None:
    print("PUREPATH_FAIL: c_make_encoder is not None")
    sys.exit(1)
print("PUREPATH_OK: c_make_encoder is None (pure-Python encoder)")

loader = unittest.defaultTestLoader
suite = unittest.TestSuite()
suite.addTests(loader.loadTestsFromName("simplejson.tests.test_decimal"))
suite.addTests(loader.loadTestsFromName("simplejson.tests.test_float"))

result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
