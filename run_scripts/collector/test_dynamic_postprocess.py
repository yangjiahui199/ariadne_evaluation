"""Run live collection/scoring coordinators against local model substitutes."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest

from run_scripts.collector import test_collect as fixtures
from run_scripts.evaluator import test_evaluate as scores
from run_scripts.runner.run import batch_lock


class DynamicPostprocessTest(unittest.TestCase):
    TARGET_MODE = 'code_traex'
    SECOND_MODE = 'native_traex'
    def setUp(self):
        self.fixture = fixtures.CollectorTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.batch = self.fixture.batch
        (self.batch/'meta.json').write_text(json.dumps({'batch_id': 'batch', 'status': 'finished'}))
        self.scorer = self.fixture.root/'fake-scorer'
        self.scorer.write_text(scores.FAKE)
        self.scorer.chmod(0o700)
        self.env = dict(self.fixture.env, SCORE_TEST_ACTIVITY=str(self.fixture.root/'score-activity'))
        self.processes = []
        self.run_lock = None
        self.addCleanup(self.stop)

    def repeat(self, mode, number):
        job = self.fixture.repeat(mode=mode, number=number)
        report = json.loads((job/'evidences/fake-response.json').read_text())
        config = json.loads((job/'case_snapshot/evaluation/scoring.json').read_text())
        (job/'evidences/fake-score.json').write_text(json.dumps(scores.fake_score(config, report)))
        return job

    def start(self):
        # An execution coordinator keeps downstream listeners alive.
        self.run_lock = batch_lock(self.batch, 'run')
        self.run_lock.__enter__()
        for stage, module, agent in [('collect', 'run_scripts.collector.collect', self.fixture.agent),
                                     ('score', 'run_scripts.evaluator.evaluate', self.scorer)]:
            out = (self.fixture.root/f'{stage}.stdout').open('w')
            err = (self.fixture.root/f'{stage}.stderr').open('w')
            self.addCleanup(out.close)
            self.addCleanup(err.close)
            script = ('from run_scripts.runner import postprocess; postprocess.RESCAN_INTERVAL=0.02; '
                      f'from {module} import main; raise SystemExit(main())')
            proc = subprocess.Popen([sys.executable, '-B', '-c', script, str(self.batch),
                                     '--trae-command', str(agent), '--concurrency', '2'],
                                    cwd=fixtures.ROOT, env=self.env, stdout=out, stderr=err)
            self.processes.append(proc)

    def stop(self):
        if self.run_lock is not None:
            self.run_lock.__exit__(None, None, None)
            self.run_lock = None
        for proc in self.processes:
            if proc.poll() is None:
                proc.terminate()
        for proc in self.processes:
            if proc.poll() is None:
                proc.wait(timeout=10)

    def until(self, predicate):
        deadline = time.monotonic()+15
        while not predicate():
            if time.monotonic() >= deadline:
                logs = '\n'.join(p.read_text() for p in self.fixture.root.glob('*.std*'))
                self.fail(f'live stage condition did not arrive: {logs}')
            time.sleep(0.01)

    def events(self, event, job, result=None):
        path = self.batch/'postprocess-events.jsonl'
        rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        label = str(job.relative_to(self.batch))
        return [row for row in rows if row['event'] == event and row['label'] == label
                and (result is None or row.get('result') == result)]

    def ready(self, job):
        return (job/'collection/success.json').exists() and (job/'evaluation/success.json').exists()

    def finish(self):
        self.run_lock.__exit__(None, None, None)
        self.run_lock = None
        for proc in self.processes:
            self.assertEqual(proc.wait(timeout=15), 0,
                             '\n'.join(p.read_text() for p in self.fixture.root.glob('*.stderr')))

    def test_child_directories_trigger_only_their_stage_and_exact_repeat(self):
        target = self.repeat(self.TARGET_MODE, 2)
        siblings = [self.repeat(self.TARGET_MODE, 1), self.repeat(self.SECOND_MODE, 2)]
        self.start()
        self.until(lambda: all(self.ready(job) for job in [target, *siblings]))
        original_collection = (target/'collection/collected.json').read_bytes()
        shutil.rmtree(target/'evaluation')
        self.until(lambda: len(self.events('score.ended', target, 'scored')) == 2 and self.ready(target))
        self.assertEqual(len(self.events('collect.ended', target, 'collected')), 1)
        self.assertEqual((target/'collection/collected.json').read_bytes(), original_collection)
        shutil.rmtree(target/'collection')
        self.until(lambda: len(self.events('collect.ended', target, 'collected')) == 2
                   and len(self.events('score.ended', target, 'scored')) == 3 and self.ready(target))
        for sibling in siblings:
            self.assertEqual(len(self.events('collect.ended', sibling, 'collected')), 1)
            self.assertEqual(len(self.events('score.ended', sibling, 'scored')), 1)
        # A new execution at the same key gets a fresh collection and score.
        shutil.rmtree(target)
        target = self.repeat(self.TARGET_MODE, 2)
        self.until(lambda: len(self.events('collect.ended', target, 'collected')) == 3
                   and len(self.events('score.ended', target, 'scored')) == 4 and self.ready(target))
        self.finish()

    def test_archived_failure_arriving_while_listening_is_collected_and_scored(self):
        target = self.repeat(self.TARGET_MODE, 1)
        report = fixtures.mark_incomplete(target)
        config = json.loads((target/'case_snapshot/evaluation/scoring.json').read_text())
        (target/'evidences/fake-score.json').write_text(json.dumps(scores.fake_score(config, report)))
        result = (target/'result.json').read_bytes()
        (target/'result.json').unlink()
        self.start()
        self.until(lambda: 'unfinished' in (self.fixture.root/'collect.stdout').read_text())
        self.assertFalse((target/'collection').exists())
        (target/'result.json').write_bytes(result)
        self.until(lambda: self.ready(target))
        self.assertEqual(len(self.events('collect.ended', target, 'collected')), 1)
        self.assertEqual(len(self.events('score.ended', target, 'scored')), 1)
        self.finish()

    def test_changed_collection_during_scoring_cannot_publish_old_score(self):
        target = self.repeat(self.SECOND_MODE, 1)
        # Test synchronization is not runtime evidence and must not invalidate
        # the collection's content fingerprint.
        blocking = '''if (evidence.parent/'block-score').exists():
    (evidence.parent/'score-entered').touch()
    while not (evidence.parent/'release-score').exists():
        time.sleep(0.01)
'''
        self.scorer.write_text(scores.FAKE.replace("Path(config['output_file']).write_bytes", blocking+
                                                   "Path(config['output_file']).write_bytes"))
        self.start()
        self.until(lambda: self.ready(target))
        (target/'block-score').touch()
        shutil.rmtree(target/'evaluation')
        self.until(lambda: (target/'score-entered').exists())
        shutil.rmtree(target/'collection')
        time.sleep(0.06)
        self.assertEqual(len(self.events('collect.ended', target)), 1)  # The scoring lease is held.
        (target/'release-score').touch()
        self.until(lambda: self.ready(target) and len(self.events('score.ended', target)) >= 3)
        self.assertTrue(any(row['result'] == 'failed' for row in self.events('score.ended', target)))
        self.assertEqual(len(self.events('collect.ended', target)), 2)
        self.finish()


class AblationDynamicPostprocessTest(DynamicPostprocessTest):
    TARGET_MODE = 'ariadne_full'
    SECOND_MODE = 'ariadne_skill_only'


if __name__ == '__main__':
    unittest.main()
