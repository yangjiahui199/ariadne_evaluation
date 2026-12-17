"""Exercise real mount isolation without calling a model or platform task."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from isolate import command
from unittest.mock import patch


@unittest.skipUnless(sys.platform == 'linux' and os.geteuid() == 0 and shutil.which('unshare'), 'requires Linux mount namespaces')
class IsolationTest(unittest.TestCase):
    def test_private_temp_persists_only_for_this_run_and_hides_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository = root/'repository'
            (repository/'benchmark_cases').mkdir(parents=True)
            (repository/'benchmark_cases/secret').write_text('hidden rubric')
            first = root/'batches/batch/case/native_traex/repeat-1'
            second = root/'batches/batch/case/native_traex/repeat-2'
            for repeat in (first, second):
                (repeat/'workspace').mkdir(parents=True)
                (repeat/'case_snapshot/evaluation').mkdir(parents=True)
                (repeat/'case_snapshot/evaluation/scoring.json').write_text('hidden rubric')
            def execute(repeat, program):
                argv = command([sys.executable, '-c', program], repeat, repository, os.environ, name='turn-01')
                result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)
            program = ('from pathlib import Path; import json; '
                       f'print(json.dumps([Path({str(second)!r}).exists(), '
                       f'Path({str(first / "case_snapshot/evaluation/scoring.json")!r}).exists(), '
                       f'Path({str(repository / "benchmark_cases/secret")!r}).exists()])); '
                       'Path("/tmp/compile_create.json").write_text("first"); Path("ok").write_text("ok")')
            self.assertEqual(execute(first, program), [False, False, False])
            self.assertTrue((first/'workspace/ok').is_file())
            self.assertEqual(execute(first, 'import json; from pathlib import Path; print(json.dumps(Path("/tmp/compile_create.json").read_text()))'), 'first')
            self.assertFalse(execute(second, 'import json; from pathlib import Path; print(json.dumps(Path("/tmp/compile_create.json").exists()))'))

    def test_legacy_four_argument_interface_keeps_live_runners_on_mount_only(self):
        argv = command(['true'], Path('/tmp/repeat'), Path('/tmp/repository'), os.environ)
        self.assertNotIn('--pid', argv)
        self.assertNotIn('launch', argv)
        self.assertIn('--mount', argv)
        self.assertEqual(argv[-4:], ['/tmp/repeat', '/tmp/repository', '--', 'true'])

    def test_missing_namespace_tool_does_not_fall_back(self):
        with patch('isolate.shutil.which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'requires unshare'):
                command(['true'], Path('/tmp/repeat'), Path('/tmp/repository'), os.environ, name='turn-01')
