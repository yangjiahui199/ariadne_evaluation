import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repair
import verify
from run_scripts.collector.collect import Job
from run_scripts.evaluator import test_evaluate as fixtures
from run_scripts.evaluator.evaluate import already_scored, read_inputs
from run_scripts.runner.postprocess import source_signature, tree_signature
from run_scripts.runner.run import write_json


class ReviewFixesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name)

    def candidate(self, instruction):
        root = self.temp/'case/native_traex/repeat-1'
        (root/'case_snapshot/messages').mkdir(parents=True)
        (root/'case_snapshot/messages/final.md').write_text(instruction)
        write_json(root/'case_snapshot/case.json', dict(messages=[dict(order=1, path='messages/final.md')]))
        for did, coverage in [('audit', 'old report'), ('release', 'new report')]:
            snapshot = root/'evidences/delivery-snapshots'/did
            snapshot.mkdir(parents=True)
            (snapshot/'source.py').write_text('value = 1\n')
            (snapshot/'README.md').write_text('unchanged documentation\n')
            (snapshot/'.coverage').write_text(coverage)
        report = dict(deliveries=[dict(delivery_id='audit', source_snapshot='old-a', evidence=[]),
                                  dict(delivery_id='release', source_snapshot='old-b', evidence=[])],
                      requirement_checks=[], stage_attempts=[])
        config = dict(deliveries=[dict(delivery_id='release', message_orders=[1])],
                      release_source_from=dict(source_delivery_id='audit', target_delivery_id='release'))
        audit = self.temp/'audit'
        (audit/'runs/case/native_traex/repeat-1').mkdir(parents=True)
        return root, report, config, audit

    def test_declared_coverage_report_exclusion_preserves_same_candidate(self):
        root, report, config, audit = self.candidate('排除编译产物、缓存、临时测试环境和报告')
        scope = dict(paths=['.'], exclude=[])
        with patch.object(repair, 'AUDIT', audit), patch.object(repair, 'source_scope', return_value=(scope, 'runtime', 'runtime')):
            proof = repair.bind_candidates(root, report, config)
        self.assertIsNotNone(proof)
        self.assertEqual(report['deliveries'][0]['source_snapshot'], report['deliveries'][1]['source_snapshot'])
        self.assertEqual(proof['runtime_scope'], scope)
        self.assertEqual(proof['excluded_generated_reports'], ['.coverage'])
        self.assertNotIn('.coverage', {r['path'] for r in proof['manifests']['audit']})
        self.assertEqual((root/'evidences/delivery-snapshots/audit/.coverage').read_text(), 'old report')

    def test_real_documentation_change_is_not_filtered(self):
        root, report, config, audit = self.candidate('排除编译产物、缓存、临时测试环境和报告')
        (root/'evidences/delivery-snapshots/release/README.md').write_text('changed documentation\n')
        with patch.object(repair, 'AUDIT', audit), patch.object(repair, 'source_scope', return_value=(dict(paths=['.'], exclude=[]), 'runtime', 'runtime')):
            self.assertIsNone(repair.bind_candidates(root, report, config))
        self.assertEqual(report['deliveries'][0]['source_snapshot'], 'old-a')
        self.assertEqual(report['deliveries'][1]['source_snapshot'], 'old-b')

    def test_report_is_not_filtered_without_case_authorization(self):
        root, report, config, audit = self.candidate('保持本轮声明的完整候选范围。')
        with patch.object(repair, 'AUDIT', audit), patch.object(repair, 'source_scope', return_value=(dict(paths=['.'], exclude=[]), 'runtime', 'runtime')):
            self.assertIsNone(repair.bind_candidates(root, report, config))

    def valid_run(self):
        fixture = fixtures.EvaluatorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        root = fixture.repeat()
        fixture.prepare_scores(root)
        (root/'collection/verification/existing-proof.json').write_text('{"proof":"valid"}\n')
        marker = fixtures.read(root/'collection/success.json')
        marker['verification_signature'] = tree_signature(root/'collection/verification')
        fixtures.write(root/'collection/success.json', marker)
        job = Job(root, root.parent.parent.name, root.parent.name, 1)
        inputs = read_inputs(job, root/'collection/success.json')
        score = fixtures.read(root/'evidences/fake-score.json')
        (root/'evaluation').mkdir()
        fixtures.write(root/'evaluation/score.json', score)
        fixtures.write(root/'evaluation/success.json', dict(schema_version='benchmark.evaluation.v1', status='success',
                       output_file='score.json', run=score['run'], provenance=inputs.provenance,
                       sha256=hashlib.sha256((root/'evaluation/score.json').read_bytes()).hexdigest()))
        return fixture, job

    def test_failed_retry_restores_latest_complete_state_and_keeps_initial_archive(self):
        fixture, job = self.valid_run()
        audit = self.temp/'audit'
        original = audit/'runs'/job.label/'original'
        (original/'collection').mkdir(parents=True)
        fixtures.write(original/'collection/collected.json', {'stale': 'initial archive'})
        initial_bytes = (original/'collection/collected.json').read_bytes()
        signatures = {name: tree_signature(job.root/name) for name in ['collection', 'evaluation']}
        fixtures.write(audit/'runs'/job.label/'result.json', dict(status='repaired'))

        def fail(*args):
            fixtures.write(job.root/'collection/collected.json', {'partial': 'invalid new data'})
            (job.root/'collection/verification/existing-proof.json').write_text('bad proof')
            fixtures.write(job.root/'evaluation/score.json', {'partial': 'bad score'})
            (job.root/'evaluation/new-file.txt').write_text('failed attempt')
            raise ValueError('reproduced post-mutation failure')

        with patch.object(repair, 'AUDIT', audit), patch.object(repair, 'BATCH', fixture.batch), patch.object(repair, 'bind_candidates', side_effect=fail):
            result = repair.repair_one(job)
        self.assertTrue(result['rolled_back'])
        self.assertEqual({name: tree_signature(job.root/name) for name in signatures}, signatures)
        self.assertEqual((original/'collection/collected.json').read_bytes(), initial_bytes)
        self.assertFalse((original/'evaluation/success.json').exists())
        self.assertEqual(fixtures.read(audit/'runs'/job.label/'result.json')['status'], 'repaired')
        self.assertTrue(already_scored(job.root/'evaluation', read_inputs(job, job.root/'collection/success.json')))

    def test_interrupt_also_restores_pre_attempt_state(self):
        fixture, job = self.valid_run()
        audit = self.temp/'audit'
        signatures = {name: tree_signature(job.root/name) for name in ['collection', 'evaluation']}

        def interrupt(*args):
            (job.root/'collection/verification/existing-proof.json').write_text('interrupted proof')
            raise KeyboardInterrupt()

        with patch.object(repair, 'AUDIT', audit), patch.object(repair, 'BATCH', fixture.batch), patch.object(repair, 'bind_candidates', side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                repair.repair_one(job)
        self.assertEqual({name: tree_signature(job.root/name) for name in signatures}, signatures)
        self.assertTrue(already_scored(job.root/'evaluation', read_inputs(job, job.root/'collection/success.json')))

    def test_rollback_publish_failure_keeps_directory_and_can_be_resumed(self):
        _, job = self.valid_run()
        audit = self.temp/'audit'
        with patch.object(repair, 'AUDIT', audit):
            attempt = repair.snapshot_attempt(job, 'retry-restoration')
        expected = {name: tree_signature(job.root/name) for name in ['collection', 'evaluation']}
        (job.root/'collection/verification/existing-proof.json').write_text('modified proof')
        (job.root/'evaluation/new-result.txt').write_text('partially published result')
        real_rename = Path.rename

        def fail_once(source, destination):
            if source == attempt/'restore/evaluation':
                raise OSError('transient publication failure')
            return real_rename(source, destination)

        with patch.object(Path, 'rename', fail_once):
            with self.assertRaisesRegex(OSError, 'transient publication failure'):
                repair.restore_attempt(job, attempt)
        self.assertTrue((job.root/'evaluation').is_dir())
        repair.restore_attempt(job, attempt)
        repair.restore_attempt(job, attempt)  # A completed rollback is also safe to repeat.
        self.assertEqual({name: tree_signature(job.root/name) for name in expected}, expected)
        self.assertEqual(fixtures.read(attempt/'restore-state.json')['status'], 'complete')

    def test_command_reports_failure_with_nonzero_status(self):
        fixture, job = self.valid_run()
        with patch.object(sys, 'argv', ['repair.py', '--apply', '--label', job.label]), \
             patch.object(repair, 'AUDIT', self.temp/'audit'), \
             patch.object(repair, 'BATCH', fixture.batch), \
             patch.object(repair, 'batch_lock', side_effect=lambda *a: nullcontext()), \
             patch.object(repair.C, 'discover', return_value=([job], [])), \
             patch.object(repair, 'write_json'), \
             patch.object(repair, 'repair_one', return_value=dict(status='failed')):
            self.assertEqual(repair.main(), 1)

    def test_full_preflight_accepts_unchanged_run(self):
        _, job = self.valid_run()
        with patch.object(verify, 'AUDIT', self.temp/'audit'):
            result = verify.validate_run(job.root)
        self.assertEqual(result['validated_provenance'], read_inputs(job, job.root/'collection/success.json').provenance)

    def test_full_preflight_rejects_changed_tool_events_and_proof(self):
        _, job = self.valid_run()
        score_marker = (job.root/'evaluation/success.json').read_bytes()
        events = job.root/'collection/tool-events.json'
        events_before = events.read_bytes()
        events.write_text(events.read_text()+'\n')
        with patch.object(verify, 'AUDIT', self.temp/'audit'):
            with self.assertRaisesRegex(Exception, 'collection evidence changed'):
                verify.validate_run(job.root)
            events.write_bytes(events_before)
            (job.root/'collection/verification/existing-proof.json').write_text('changed proof')
            with self.assertRaisesRegex(Exception, 'collection evidence changed'):
                verify.validate_run(job.root)
        self.assertEqual((job.root/'evaluation/success.json').read_bytes(), score_marker)

    def test_full_preflight_rejects_changed_raw_input_signature(self):
        _, job = self.valid_run()
        marker = fixtures.read(job.root/'collection/success.json')
        marker['input_signature'] = source_signature(job, 'collect')
        fixtures.write(job.root/'collection/success.json', marker)
        fixtures.write(job.root/'evidences/new-runtime-evidence.json', {'unexpected': 'new raw evidence'})
        with patch.object(verify, 'AUDIT', self.temp/'audit'):
            with self.assertRaisesRegex(Exception, 'different execution inputs'):
                verify.validate_run(job.root)


if __name__ == '__main__':
    unittest.main()
