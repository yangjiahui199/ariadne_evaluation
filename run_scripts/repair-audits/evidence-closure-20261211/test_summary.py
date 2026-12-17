from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
import io
import json
import shutil
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import summarize
from run_scripts.evaluator import test_evaluate as fixtures
from run_scripts.collector.collect import Job
from run_scripts.evaluator.evaluate import read_inputs
from run_scripts.runner.postprocess import file_signature, source_signature, tree_signature


class CurrentSummaryTest(unittest.TestCase):
    def fixture(self):
        fixture = fixtures.EvaluatorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        root = fixture.repeat()
        fixture.prepare_scores(root)
        (root/'evaluation').mkdir()
        proof = root/'collection/verification/proof.json'
        proof.write_text('{"proof":"original"}\n')
        job = Job(root, root.parent.parent.name, root.parent.name, 1)
        cm = fixtures.read(root/'collection/success.json')
        cm.update(verification_signature=tree_signature(root/'collection/verification'), input_signature=source_signature(job, 'collect'))
        fixtures.write(root/'collection/success.json', cm)
        inputs = read_inputs(job, root/'collection/success.json')
        score = fixtures.read(root/'evidences/fake-score.json')
        fixtures.write(root/'evaluation/score.json', score)
        fixtures.write(root/'evaluation/success.json', dict(schema_version='benchmark.evaluation.v1', status='success',
                       run=score['run'], output_file='score.json', provenance=inputs.provenance,
                       sha256=file_signature(root/'evaluation/score.json')))
        return fixture, root, proof

    def test_current_valid_data_is_fully_checked(self):
        _, root, _ = self.fixture()
        result = summarize.validate_current(root)
        self.assertEqual(result['score_sha256'], file_signature(root/'evaluation/score.json'))
        self.assertEqual(result['input_stamp'], summarize.input_stamp(root))

    def test_changed_or_deleted_proof_is_rejected_with_unchanged_scores(self):
        for delete in [False, True]:
            fixture, root, proof = self.fixture()
            score_hash = file_signature(root/'evaluation/score.json')
            if delete:
                proof.unlink()
            else:
                proof.write_text('{"proof":"changed"}\n')
            with self.assertRaisesRegex(Exception, 'collection evidence changed'):
                summarize.validate_current(root)
            self.assertEqual(file_signature(root/'evaluation/score.json'), score_hash)

    def test_changed_raw_logs_are_rejected(self):
        _, root, _ = self.fixture()
        (root/'evidences/new-log.json').write_text('{"new":"raw evidence"}\n')
        with self.assertRaisesRegex(Exception, 'different execution inputs'):
            summarize.validate_current(root)

    def test_changed_tool_index_is_rejected(self):
        _, root, _ = self.fixture()
        path = root/'collection/tool-events.json'
        path.write_text(path.read_text()+'\n')
        with self.assertRaisesRegex(Exception, 'collection evidence changed'):
            summarize.validate_current(root)

    def test_change_after_preflight_blocks_aggregation(self):
        fixture, root, proof = self.fixture()
        validated = summarize.validate_current(root)
        audit = fixture.root/'audit'
        audit.mkdir()
        fixtures.write(audit/'baseline.json', {fixture.batch.name:{'meta.json':file_signature(fixture.batch/'meta.json')}})
        proof.write_text('{"proof":"edited after validation"}\n')
        with patch.object(summarize, 'AUDIT', audit), patch.object(summarize, 'BATCHES', [fixture.batch]), patch.object(summarize, 'EXPECTED_RUNS', 1):
            with self.assertRaisesRegex(Exception, 'input changed after complete validation'):
                summarize.aggregate({str(root):validated}, 'validation-start')
        self.assertFalse((audit/'summary.json').exists())

    def test_failure_replaces_current_pass_claim_and_preserves_history(self):
        fixture, root, proof = self.fixture()
        audit = fixture.root/'audit'
        audit.mkdir()
        fixtures.write(audit/'summary.json', dict(status='passed', validated_runs=400))
        proof.unlink()
        output = io.StringIO()
        with patch.object(summarize, 'AUDIT', audit), patch.object(summarize, 'BATCHES', [fixture.batch]), \
             patch.object(summarize, 'EXPECTED_RUNS', 1), patch.object(summarize, 'ProcessPoolExecutor', ThreadPoolExecutor), redirect_stdout(output):
            result = summarize.main(['--workers', '1'])
        current = fixtures.read(audit/'summary.json')
        self.assertEqual(result, 1)
        self.assertEqual(current['status'], 'failed')
        self.assertFalse(current['full_input_preflight'])
        self.assertEqual(current['validated_runs'], 0)
        self.assertEqual(len(current['failures']), 1)
        self.assertEqual(len(list((audit/'summary-history').glob('*.json'))), 1)
        self.assertIn('SUMMARY_FAILED', output.getvalue())


if __name__ == '__main__':
    unittest.main()
