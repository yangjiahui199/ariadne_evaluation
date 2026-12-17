"""Exercise subprocess exit grace with real local processes, without runtimes."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest


GUARD = Path(__file__).with_name('process_guard.py')

CHILD = r'''
import os, signal, sys, time
from pathlib import Path
root = Path(sys.argv[1])
def terminated(signum, frame):
    (root/'term').write_text(str(time.monotonic()))
    if sys.argv[3] != 'ignore':
        sys.exit(0)
signal.signal(signal.SIGTERM, terminated)
(root/'child.pid').write_text(str(os.getpid()))
if sys.argv[3] == 'tree' and os.fork() == 0:
    os.setsid()
    (root/'grandchild.pid').write_text(str(os.getpid()))
time.sleep(float(sys.argv[2]))
(root/'natural-exit').write_text('done')
'''

LEADER = r'''
import subprocess, sys, time
from pathlib import Path
root = Path(sys.argv[1])
subprocess.Popen([sys.executable, '-c', sys.argv[2], str(root), sys.argv[3], sys.argv[4]],
                 start_new_session=True)
while not (root/'child.pid').exists():
    time.sleep(0.01)
(root/'leader-exit').write_text(str(time.monotonic()))
sys.exit(int(sys.argv[5]))
'''


class ProcessGuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.report = self.root/'guard.json'
        self.cleanup_report = self.root/'guard.cleanup.json'
        self.stderr = self.root/'stderr'

    def launch(self, duration, code=0, ignore_term=False, grace=None, tree=False):
        guard = GUARD
        if grace is not None:
            guard = self.root/'fast-guard.py'
            guard.write_text(GUARD.read_text().replace('EXIT_GRACE = 60',
                                                       f'EXIT_GRACE = {grace}'))
        with (self.root/'stdout').open('wb') as out, self.stderr.open('wb') as err:
            proc = subprocess.Popen(
                [sys.executable, '-B', str(guard), str(os.getpid()), str(self.report),
                 sys.executable, '-c', LEADER, str(self.root), CHILD, str(duration),
                 'tree' if tree else 'ignore' if ignore_term else 'exit', str(code)],
                stdout=out, stderr=err)
        def cleanup():
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
        self.addCleanup(cleanup)
        return proc

    def wait_for_grace(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if 'waiting up to 60 seconds' in self.stderr.read_text():
                return
            time.sleep(0.02)
        self.fail('guard did not enter exit grace')

    def assert_reaped(self):
        pid = int((self.root/'child.pid').read_text())
        self.assertFalse(Path(f'/proc/{pid}').exists(), 'descendant was not reaped')

    def test_natural_exit_preserves_success_and_failure_codes(self):
        for code in (0, 7):
            with self.subTest(code=code):
                for name in ('child.pid', 'leader-exit', 'natural-exit'):
                    (self.root/name).unlink(missing_ok=True)
                proc = self.launch(1, code=code)
                self.assertEqual(proc.wait(timeout=10), code, self.stderr.read_text())
                self.assertTrue((self.root/'natural-exit').exists())
                self.assertFalse((self.root/'term').exists())
                self.assertFalse(self.report.exists())
                self.assert_reaped()

    def test_descendant_can_exit_near_end_of_grace(self):
        proc = self.launch(0.65, grace=0.8)
        self.assertEqual(proc.wait(timeout=5), 0, self.stderr.read_text())
        self.assertTrue((self.root/'natural-exit').exists())
        self.assertFalse((self.root/'term').exists())
        self.assertFalse(self.report.exists())
        self.assert_reaped()

    def test_sixty_second_grace_kills_directly_and_preserves_command_code(self):
        proc = self.launch(180, code=7, ignore_term=True)
        self.assertEqual(proc.wait(timeout=75), 7, self.stderr.read_text())
        exited = float((self.root/'leader-exit').read_text())
        self.assertGreaterEqual(time.monotonic() - exited, 60)
        self.assertFalse((self.root/'term').exists(), 'SIGTERM must not precede SIGKILL')
        self.assertFalse(self.report.exists(), 'successful cleanup must not trigger legacy runners')
        report = json.loads(self.cleanup_report.read_text())
        self.assertEqual(report['status'], 'cleaned_up')
        self.assertEqual(report['command_exit_code'], 7)
        self.assertEqual(report['wait_seconds'], 60)
        self.assertNotIn('error', report)
        child = report['processes'][0]
        self.assertEqual(child['pid'], int((self.root/'child.pid').read_text()))
        self.assertEqual(child['signal'], 'SIGKILL')
        self.assertEqual(child['cwd'], str(Path.cwd()))
        self.assertEqual(child['cmdline'][0], sys.executable)
        self.assertFalse((self.root/'natural-exit').exists())
        self.assert_reaped()

    def test_forced_cleanup_preserves_success_and_reaps_detached_grandchildren(self):
        proc = self.launch(180, grace=0.4, tree=True)
        self.assertEqual(proc.wait(timeout=5), 0, self.stderr.read_text())
        self.assertFalse((self.root/'term').exists())
        self.assertFalse(self.report.exists())
        report = json.loads(self.cleanup_report.read_text())
        expected = {int((self.root/name).read_text())
                    for name in ('child.pid', 'grandchild.pid')}
        self.assertEqual({p['pid'] for p in report['processes']}, expected)
        for pid in expected:
            self.assertFalse(Path(f'/proc/{pid}').exists(), 'descendant was not reaped')
        self.assertEqual(report['command_exit_code'], 0)

    def test_interrupt_during_grace_starts_cleanup_immediately(self):
        proc = self.launch(60)
        self.wait_for_grace()
        interrupted = time.monotonic()
        proc.send_signal(signal.SIGTERM)
        self.assertEqual(proc.wait(timeout=5), 125, self.stderr.read_text())
        self.assertLess(time.monotonic() - interrupted, 5)
        self.assertEqual(json.loads(self.report.read_text())['error'],
                         'batch interrupted by SIGTERM; local subprocess tree cleaned up')
        self.assertFalse((self.root/'natural-exit').exists())
        self.assert_reaped()


if __name__ == '__main__':
    unittest.main()
