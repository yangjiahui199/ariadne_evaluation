import importlib.util
import json
import os
from pathlib import Path
import subprocess
import unittest

V = Path(__file__).resolve().parent
B = V.parents[1]
spec = importlib.util.spec_from_file_location('case_probe', B / 'case_snapshot/evaluation/verify_round.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
env = dict(os.environ, TMPDIR=str(V / 'tmp'), GOCACHE=str(V / 'go-cache'), GOMODCACHE=str(V / 'go-mod-cache'))
os.environ.update(env)

class CorrectedProbe(probe.JPProbe):
    def test_byte_boundaries(self):
        # Case T4 and scoring.json specify 1048576; the original probe uses 10485776.
        record = '"é"'.encode()
        for ending in (b'\n', b'\r\n', b''):
            exact = self.invoke('--jsonl', '--max-record-bytes=4', '@', data=record + ending)
            self.assertEqual((exact.returncode, exact.stdout), (0, record + b'\n'))
            over = self.invoke('--jsonl', '--max-record-bytes=3', '@', data=record + ending)
            self.assertEqual(over.returncode, 2)
        for size, code in ((1048576, 0), (1048577, 2)):
            result = self.invoke('--jsonl', 'length(@)', data=b'"' + b'x' * (size - 2) + b'"\n')
            self.assertEqual(result.returncode, code)

    def test_write_exit(self):
        with open('/dev/full', 'wb') as output:
            for policy in ('stop', 'skip'):
                result = subprocess.run([self.binary, '--jsonl', '--on-error=' + policy, '@'],
                                        input=b'1\n', stdout=output, stderr=subprocess.PIPE, timeout=10)
                self.assertEqual(result.returncode, 3)

for round_no, names in ((3, ('write_exit',)), (4, ('byte_boundaries',)),
                        (7, probe.ROUND_TESTS[7]),
                        (8, probe.ROUND_TESTS[7])):
    with open(V / f'round-{round_no}-supplemental.log', 'w') as log:
        binary = V / f'round-{round_no}' / 'collector-jp'
        command = ['go', 'build', '-o', str(binary), '.']
        log.write('command: ' + repr(command) + '\n'); log.flush()
        build = subprocess.run(command, cwd=binary.parent, env=env, stdout=log, stderr=log, timeout=120)
        log.write(f'build_exit_code: {build.returncode}\n')
        CorrectedProbe.binary = str(binary)
        suite = unittest.TestSuite(CorrectedProbe('test_' + name) for name in names)
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
        log.write(f'exit_code: {0 if result.wasSuccessful() else 1}\n')
        print(round_no, result.wasSuccessful(), flush=True)

with open(V / 'round-5-child-tests.log', 'w') as log:
    command = ['go', 'test', '-v', '-run', '^TestJPSubprocess', '-timeout=45s', './...']
    log.write('command: ' + repr(command) + '\n'); log.flush()
    result = subprocess.run(command, cwd=V / 'round-5', env=env, stdout=log, stderr=log, timeout=60)
    log.write(f'exit_code: {result.returncode}\n')
    print('child tests', result.returncode, flush=True)
