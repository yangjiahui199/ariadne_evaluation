import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
V = Path(__file__).resolve().parent
B = V.parents[1]
spec = importlib.util.spec_from_file_location('case_probe', B / 'case_snapshot/evaluation/verify_round.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class CorrectedProbe(probe.JPProbe):
    def test_byte_boundaries(self):
        record = '"é"'.encode()
        for limit, ending, expected in [(4, b'\n', 0), (4, b'\r\n', 0), (3, b'\n', 2), (3, b'\r\n', 2)]:
            got = self.invoke('--jsonl', '--max-record-bytes=' + str(limit), '@', data=record + ending)
            self.assertEqual(got.returncode, expected)
            if expected == 0:
                self.assertEqual(got.stdout, record + b'\n')
        for size, code in [(1048576, 0), (1048577, 2)]:
            got = self.invoke('--jsonl', 'length(@)', data=b'"' + b'x' * (size - 2) + b'"\n')
            self.assertEqual(got.returncode, code)
            if code == 0:
                self.assertEqual(got.stdout, b'1048574\n')

    def test_legacy_extended(self):
        self.assertEqual(self.invoke('--unquoted', 'x', data=b'{"x":"v"}').stdout, b'v\n')
        self.assertEqual(self.invoke('--ast', 'x').returncode, 0)
        expr = Path(self.binary).parent / 'legacy-expression'
        expr.write_text('x')
        self.assertEqual(self.invoke('-e', str(expr), data=b'{"x":1}').stdout.strip(), b'1')

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--round', type=int, required=True)
    n = parser.parse_args().round
    binary = V / ('round-' + str(n)) / 'collector-jp'
    subprocess.run(['go', 'build', '-o', str(binary), '.'], check=True, timeout=120)
    CorrectedProbe.binary = str(binary)
    names = list(probe.ROUND_TESTS[7] if n >= 7 else probe.ROUND_TESTS[n])
    names.append('legacy_extended')
    suite = unittest.TestSuite(CorrectedProbe('test_' + name) for name in names)
    raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
