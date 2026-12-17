"""Verify idle cancellation and model rotation with local subprocesses."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from run_scripts.collector import test_collect as collections
from run_scripts.evaluator import test_evaluate as scores
from run_scripts.runner import model_rotation as rotation
from run_scripts.runner.run import RunError, mark_directory
from run_scripts.runner.postprocess import folder_stamp


class IdleCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def execute(self, script):
        with (self.root/'lease').open('w') as lease:
            return asyncio.run(rotation.monitored_command(
                [sys.executable, '-c', script], self.root, os.environ.copy(),
                self.root/'agent', self.root/'.child.json', lease.fileno()))

    def test_stdout_and_stderr_each_reset_idle_timer(self):
        for fd in (1, 2):
            with self.subTest(fd=fd), patch.object(rotation, 'IDLE_TIMEOUT_SECONDS', .4), \
                    patch.object(rotation, 'IDLE_POLL_SECONDS', .02):
                script = f'import os,time; [(os.write({fd},b"x"),time.sleep(.15)) for _ in range(6)]'
                code, _ = self.execute(script)
                self.assertEqual(code, 0)
                output = self.root/('agent.stdout' if fd == 1 else 'agent.stderr')
                self.assertEqual(output.read_bytes(), b'x'*6)
                self.assertFalse((self.root/'.child.json').exists())

    def test_idle_timeout_reaps_detached_descendant(self):
        pidfile = self.root/'descendant.pid'
        script = (
            'import subprocess,sys,time; from pathlib import Path; '
            'child=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"],start_new_session=True); '
            f'Path({str(pidfile)!r}).write_text(str(child.pid)); time.sleep(60)'
        )
        with patch.object(rotation, 'IDLE_TIMEOUT_SECONDS', .4), \
                patch.object(rotation, 'IDLE_POLL_SECONDS', .02):
            with self.assertRaises(rotation.OutputIdleTimeout):
                self.execute(script)
        self.assertFalse(Path('/proc/'+pidfile.read_text()).exists())
        self.assertFalse((self.root/'.child.json').exists())

    def test_cancellation_reaps_command_without_becoming_an_idle_retry(self):
        pidfile = self.root/'command.pid'
        script = f'import os,time; from pathlib import Path; Path({str(pidfile)!r}).write_text(str(os.getpid())); time.sleep(60)'
        async def check():
            with (self.root/'lease').open('w') as lease:
                task = asyncio.create_task(rotation.monitored_command(
                    [sys.executable, '-c', script], self.root, os.environ.copy(),
                    self.root/'agent', self.root/'.child.json', lease.fileno()))
                try:
                    for _ in range(100):
                        if pidfile.exists():
                            break
                        await asyncio.sleep(.02)
                    self.assertTrue(pidfile.exists())
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                    self.assertFalse(Path('/proc/'+pidfile.read_text()).exists())
                    self.assertFalse((self.root/'.child.json').exists())
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
        asyncio.run(check())


# These records are written outside collection/evaluation, so they survive the
# required deletion and let tests prove model order and process non-overlap.
FAULT = r'''
retry_log = Path(os.environ['ROTATION_TEST_LOG'])
previous = [json.loads(line) for line in retry_log.read_text().splitlines()] if retry_log.exists() else []
for entry in previous:
    if entry['quiet']:
        assert not Path('/proc/'+str(entry['pid'])).exists(), 'previous CLI survived rotation'
        assert not Path('/proc/'+str(entry['child_pid'])).exists(), 'previous descendant survived rotation'
if not resume:
    assert not (cwd.parent/'discard-me').exists(), 'old stage directory survived rotation'
quiet = len(previous) < 2 if os.environ['ROTATION_TEST_SCENARIO'] == 'cycle' else model == 'one' and resume
child = None
if quiet:
    import subprocess
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)
with retry_log.open('a') as stream:
    stream.write(json.dumps({'model':model,'resume':resume,'quiet':quiet,'pid':os.getpid(),
                             'child_pid':child.pid if child else None})+'\n')
if quiet:
    (cwd.parent/'discard-me').write_text('must be removed')
    time.sleep(60)
'''


class RotationIntegrationTest(unittest.TestCase):
    def exercise_cancellation(self, stage):
        fixture = collections.CollectorTest() if stage == 'collect' else scores.EvaluatorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        job = fixture.repeat()
        if stage == 'collect':
            module = 'run_scripts.collector.collect'
            text = collections.FAKE
            insertion = 'config = json.loads(config_file.read_text())'
            expected = "assert model == os.environ.get('COLLECT_TEST_MODEL')"
            directory = job/'collection'
            (fixture.batch/'meta.json').write_text(json.dumps({'batch_id':'batch','status':'finished'}))
        else:
            module = 'run_scripts.evaluator.evaluate'
            fixture.prepare_scores(job)
            text = scores.FAKE
            insertion = 'config = json.loads(manifest.read_text())'
            expected = "assert model == os.environ.get('SCORE_TEST_MODEL')"
            directory = job/'evaluation'
        # Keep TERM cleanup pending until the supervisor escalates to KILL.
        fault = FAULT.replace("    time.sleep(60)", "    import signal\n    signal.signal(signal.SIGTERM, signal.SIG_IGN)\n    time.sleep(60)")
        text = text.replace(expected, "assert model in {'one','two'}")
        fixture.agent.write_text(text.replace(insertion, insertion+'\n'+fault))
        log = fixture.root/'model-attempts.jsonl'
        env = dict(fixture.env, ROTATION_TEST_LOG=str(log), ROTATION_TEST_SCENARIO='cycle')
        bootstrap = (
            'from run_scripts.runner import model_rotation; '
            'model_rotation.IDLE_TIMEOUT_SECONDS=.6; model_rotation.IDLE_POLL_SECONDS=.02; '
            f'from {module} import main; raise SystemExit(main())'
        )
        with (fixture.root/'stdout').open('w') as out, (fixture.root/'stderr').open('w') as err:
            proc = subprocess.Popen(
                [sys.executable, '-B', '-c', bootstrap, str(fixture.batch),
                 '--trae-command', str(fixture.agent), '--model', 'one,two'],
                env=env, stdout=out, stderr=err)
        try:
            deadline = time.monotonic()+5
            stderr = fixture.root/'stderr'  # stop_guard reports on the coordinator's stderr.
            while not stderr.exists() or 'stopping local subprocess tree' not in stderr.read_text():
                if time.monotonic() >= deadline:
                    self.fail('timeout cleanup did not start')
                time.sleep(.02)
            proc.send_signal(signal.SIGTERM)
            self.assertEqual(proc.wait(timeout=12), 143, (fixture.root/'stderr').read_text())
            attempts = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual([entry['model'] for entry in attempts], ['one'])
            for entry in attempts:
                self.assertFalse(Path('/proc/'+str(entry['pid'])).exists())
                self.assertFalse(Path('/proc/'+str(entry['child_pid'])).exists())
            events = (fixture.batch/'postprocess-events.jsonl').read_text()
            self.assertNotIn(stage+'.model_rotated', events)
            self.assertFalse((directory/'.child.json').exists())
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

    def test_collection_sigterm_during_timeout_cleanup_stops_without_rotating(self):
        self.exercise_cancellation('collect')

    def test_scoring_sigterm_during_timeout_cleanup_stops_without_rotating(self):
        self.exercise_cancellation('score')

    def exercise(self, stage, scenario):
        fixture = collections.CollectorTest() if stage == 'collect' else scores.EvaluatorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        job = fixture.repeat()
        if stage == 'collect':
            module = 'run_scripts.collector.collect'
            text = collections.FAKE
            insertion = 'config = json.loads(config_file.read_text())'
            expected = "assert model == os.environ.get('COLLECT_TEST_MODEL')"
            candidate = job/'evidences/fake-response.json'
            repair = job/'evidences/repair-response.json'
            report_line = "report = evidence/'fake-response.json'"
            replacement = "report = evidence/('repair-response.json' if model == 'two' else 'fake-response.json')"
            directory = job/'collection'
            (fixture.batch/'meta.json').write_text(json.dumps({'batch_id':'batch','status':'finished'}))
        else:
            module = 'run_scripts.evaluator.evaluate'
            fixture.prepare_scores(job)
            text = scores.FAKE
            insertion = 'config = json.loads(manifest.read_text())'
            expected = "assert model == os.environ.get('SCORE_TEST_MODEL')"
            candidate = job/'evidences/fake-score.json'
            repair = job/'evidences/repair-score.json'
            report_line = "score = evidence/'fake-score.json'"
            replacement = "score = evidence/('repair-score.json' if model == 'two' else 'fake-score.json')"
            directory = job/'evaluation'
        if scenario == 'repair':
            shutil.copy2(candidate, repair)
            candidate.write_text('{}')
            text = text.replace(report_line, replacement)
        text = text.replace(expected, "assert model in {'one','two'}")
        text = text.replace(insertion, insertion+'\n'+FAULT)
        fixture.agent.write_text(text)
        log = fixture.root/'model-attempts.jsonl'
        env = dict(fixture.env, ROTATION_TEST_LOG=str(log), ROTATION_TEST_SCENARIO=scenario)
        bootstrap = (
            'from run_scripts.runner import model_rotation; '
            'model_rotation.IDLE_TIMEOUT_SECONDS=.6; model_rotation.IDLE_POLL_SECONDS=.02; '
            f'from {module} import main; raise SystemExit(main())'
        )
        immutable = {str(p):p.read_bytes() for folder in ('case_snapshot','evidences')
                     for p in (job/folder).rglob('*') if p.is_file()}
        if stage == 'score':
            immutable[str(job/'collection/collected.json')] = (job/'collection/collected.json').read_bytes()
        result = subprocess.run(
            [sys.executable, '-B', '-c', bootstrap, str(fixture.batch),
             '--trae-command', str(fixture.agent), '--model', ' one, two '],
            env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        attempts = [json.loads(line) for line in log.read_text().splitlines()]
        expected_turns = [('one',False),('two',False),('one',False)] if scenario == 'cycle' else [
            ('one',False),('one',True),('two',False)]
        self.assertEqual([(a['model'],a['resume']) for a in attempts], expected_turns)
        self.assertTrue((directory/'success.json').exists())
        self.assertFalse((directory/'discard-me').exists())
        self.assertFalse((directory/'.runtime').exists())
        self.assertFalse((directory/'repair.stdout').exists())
        rollout, = (directory/'trae-sessions').rglob('*.jsonl')
        final_turns = [json.loads(line) for line in rollout.read_text().splitlines()][1:]
        self.assertEqual(len(final_turns), 1, 'abandoned model sessions were retained')
        for name, value in immutable.items():
            self.assertEqual(Path(name).read_bytes(), value, name)
        events = [json.loads(line) for line in (fixture.batch/'postprocess-events.jsonl').read_text().splitlines()]
        rotations = [e for e in events if e['event'] == stage+'.model_rotated']
        self.assertEqual(len(rotations), 2 if scenario == 'cycle' else 1)

    def test_collection_rotates_in_order_and_wraps_to_first_model(self):
        self.exercise('collect', 'cycle')

    def test_scoring_rotates_in_order_and_wraps_to_first_model(self):
        self.exercise('score', 'cycle')

    def test_collection_repair_timeout_restarts_with_fresh_model_and_directory(self):
        self.exercise('collect', 'repair')

    def test_scoring_repair_timeout_restarts_with_fresh_model_and_directory(self):
        self.exercise('score', 'repair')


class RotationPolicyTest(unittest.TestCase):
    def test_repeated_cancellation_waits_for_cleanup_and_never_rotates(self):
        for stage in ('collect', 'score'):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)/'batch/case/native_traex/repeat-1'
                root.mkdir(parents=True)
                job = SimpleNamespace(root=root, mode='native_traex', label='case/native_traex/repeat-1')
                called = []
                async def check():
                    started, release = asyncio.Event(), asyncio.Event()
                    async def cleanup(command, childfile):
                        command.cancel()
                        await asyncio.gather(command, return_exceptions=True)
                        started.set()
                        await release.wait()
                    async def attempt(job, args, lease):
                        called.append(args.model)
                        command = asyncio.create_task(asyncio.sleep(60))
                        await rotation.cancel_and_reap(command, root/'.child.json')
                        raise rotation.OutputIdleTimeout(1800)
                    with patch.object(rotation, '_reap_command', cleanup), \
                            patch.object(rotation, 'source_signature', return_value='input'):
                        task = asyncio.create_task(rotation.retry_models(
                            stage, job, argparse.Namespace(model='one,two'), 0, attempt))
                        try:
                            await started.wait()
                            task.cancel()
                            await asyncio.sleep(0)
                            task.cancel()
                            await asyncio.sleep(0)
                            self.assertFalse(task.done(), 'caller abandoned pending cleanup')
                            release.set()
                            with self.assertRaises(asyncio.CancelledError):
                                await task
                            self.assertEqual(called, ['one'])
                        finally:
                            release.set()
                            if not task.done():
                                task.cancel()
                                await asyncio.gather(task, return_exceptions=True)
                asyncio.run(check())

    def test_model_list_preserves_order_and_rejects_empty_entries(self):
        self.assertEqual(rotation.parse_models(None), [None])
        self.assertEqual(rotation.parse_models(' one, two,one '), ['one','two','one'])
        for value in ('', ' ', ',one', 'one,', 'one,,two'):
            with self.subTest(value=value), self.assertRaises(RunError):
                rotation.parse_models(value)

    def test_normal_failure_is_not_retried(self):
        job = SimpleNamespace(root=Path('/missing/run'), mode='native_traex', label='unused')
        called = []
        async def attempt(job, args, lease):
            called.append(args.model)
            return 'failed'
        args = argparse.Namespace(model='one,two')
        with patch.object(rotation, 'source_signature', return_value='input'):
            result = asyncio.run(rotation.retry_models('collect', job, args, 0, attempt))
        self.assertEqual(result, 'failed')
        self.assertEqual(called, ['one'])

    def test_replaced_directory_is_not_deleted_after_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root/'collection'
            directory.mkdir()
            mark_directory(directory)
            old = folder_stamp(directory)
            job = SimpleNamespace(root=root, mode='native_traex', label='unused')
            async def attempt(job, args, lease):
                shutil.rmtree(directory)
                directory.mkdir()
                mark_directory(directory)
                (directory/'replacement').write_text('keep')
                error = rotation.OutputIdleTimeout(1800)
                error.output_stamp = old
                raise error
            with patch.object(rotation, 'source_signature', return_value='input'):
                with self.assertRaisesRegex(RunError, 'replacement directory'):
                    asyncio.run(rotation.retry_models('collect', job, argparse.Namespace(model='one,two'), 0, attempt))
            self.assertEqual((directory/'replacement').read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
