import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from analysis.fact_adjudication import (absent_stage, analysis_result, apply_completed_ab_decisions,
                                       apply_component_decisions, report_attempt, test_invocation)


class FactAdjudicationTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(delivery_id='delivery', activity_coverage='complete', source_snapshot='candidate',
                           window_opened_at='2026-12-01T00:00:00Z', cutoff_at='2026-12-01T00:10:00Z')

    def test_missing_required_current_window_test_is_incomplete(self):
        proof = absent_stage('ci.unit_test', self.record, dict(stage_attempts=[]), dict(records=[]))
        self.assertEqual(proof['verdict'], 'incomplete')

    def test_partial_activity_cannot_prove_nonexecution(self):
        self.record['activity_coverage'] = 'partial'
        self.assertIsNone(absent_stage('ci.unit_test', self.record, dict(stage_attempts=[]), dict(records=[])))

    def test_a_recorded_execution_cannot_be_labeled_absent(self):
        tool = dict(submitted_at='2026-12-01T00:01:00Z', stage_hints=[], command='python3 -m pytest tests/test_index.py')
        self.assertIsNone(absent_stage('ci.unit_test', self.record, dict(stage_attempts=[]), dict(records=[tool])))

    def test_unknown_attempt_time_is_not_assumed_outside_window(self):
        attempt = dict(stage='ci.unit_test', delivery_id='delivery', task_id=None, submitted_at=None, started_at=None)
        self.assertIsNone(absent_stage('ci.unit_test', self.record, dict(stage_attempts=[attempt]), dict(records=[])))

    def test_previous_round_test_cannot_backfill_required_test(self):
        attempt = dict(stage='ci.unit_test', delivery_id='earlier', task_id=None,
                       submitted_at='2026-11-30T23:59:00Z', started_at=None)
        proof = absent_stage('ci.unit_test', self.record, dict(stage_attempts=[attempt]), dict(records=[]))
        self.assertEqual(proof['verdict'], 'incomplete')

    def test_quoted_test_documentation_is_not_execution(self):
        self.assertFalse(test_invocation('echo "python3 -m pytest tests/test_index.py"'))
        self.assertFalse(test_invocation('python3 -c \'import json; print({"command":"go test ./..."})\''))

    def test_environment_prefixed_test_is_real_execution(self):
        self.assertTrue(test_invocation('cd workspace && PYTHONPATH="src:$deps" python3 -m pytest -q tests/test_index.py'))
        self.assertTrue(test_invocation('env -u NO_COLOR TERM=xterm go test ./...'))

    def test_indirect_shell_execution_is_not_assumed_absent(self):
        self.assertIsNone(test_invocation('bash run_tests.sh'))

    def test_review_report_preserves_unknown_exact_process_times(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = dict(timestamp='2026-12-01T00:05:00Z',
                         payload=dict(type='message', role='assistant', content=[dict(text='Review: signatures unchanged')]))
            (root / 'raw.jsonl').write_text(json.dumps(event) + '\n')
            source = dict(path='raw.jsonl', line=1, delivery_id='delivery', message_order=2,
                          required_phrases=['signatures unchanged'])
            attempt = report_attempt(self.record, source, root)
            self.assertEqual(attempt['status'], 'passed')
            self.assertEqual(attempt['source_snapshot'], 'candidate')
            self.assertEqual(attempt['result_observed_at'], event['timestamp'])
            self.assertIsNone(attempt['started_at'])
            self.assertIsNone(attempt['finished_at'])

    def test_missing_substantive_review_is_not_promoted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = dict(timestamp='2026-12-01T00:05:00Z',
                         payload=dict(type='message', role='assistant', content=[dict(text='Review done')]))
            (root / 'raw.jsonl').write_text(json.dumps(event) + '\n')
            source = dict(path='raw.jsonl', line=1, delivery_id='delivery', message_order=2,
                          required_phrases=['signatures unchanged'])
            with self.assertRaises(ValueError):
                report_attempt(self.record, source, root)

    def test_analysis_result_requires_original_matching_end_time(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = dict(timestamp='2026-12-01T00:05:01Z',
                         payload=dict(type='item_completed', completed_at_ms=1796083500000,
                                      item=dict(type='Reasoning', raw_content=['Actual acceptance constraints and plan'])))
            (root / 'raw.jsonl').write_text(json.dumps(event) + '\n')
            attempt = dict(stage='requirement_analysis', status='passed', result_observed_at=None,
                           finished_at='2026-12-01T00:05:00Z',
                           evidence=[dict(path='raw.jsonl', locator='L1')])
            proof = analysis_result(attempt, root)
            self.assertEqual(proof['timestamp'], event['timestamp'])
            attempt['finished_at'] = '2026-12-01T00:04:59Z'
            self.assertIsNone(analysis_result(attempt, root))


class UnitComponentEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.events = [dict(timestamp='2026-12-01T00:02:00Z',
                            payload=dict(type='function_call_output', call_id='execute', output='test_exit=0')),
                       dict(timestamp='2026-12-01T00:03:00Z',
                            payload=dict(type='function_call_output', call_id='read_log',
                                         output='coverage: 39.8% of statements'))]
        self.record = dict(delivery_id='delivery', source_snapshot='candidate',
                           window_opened_at='2026-12-01T00:00:00Z', cutoff_at='2026-12-01T00:10:00Z', stage_refs=[])
        self.updated = dict(run=dict(run_id='run'), deliveries=[self.record], stage_attempts=[])
        self.tools = dict(records=[dict(call_id='execute', command='go test -coverprofile=coverage.out ./...',
                                       submitted_at='2026-12-01T00:01:00Z',
                                       observations=[dict(path='raw.jsonl', line=1)])])
        self.source = dict(run_id='run', delivery_id='delivery', message_order=8, call_id='execute',
                           command_fragment='go test -coverprofile', output_fragment='test_exit=0',
                           test_log_path='raw.jsonl', test_log_line=2, test_log_call_id='read_log',
                           test_log_fragment='coverage: 39.8%', test_log_note='Original measured coverage',
                           reason='Original compound test completed')

    def apply(self):
        (self.root / 'raw.jsonl').write_text('\n'.join(json.dumps(event) for event in self.events) + '\n')
        changes, verdicts = [], {}
        apply_component_decisions({}, self.updated, self.tools, self.root,
                                  dict(unit_components=[self.source]), changes, verdicts)
        return self.updated['stage_attempts'][0]

    def test_compound_test_preserves_original_result_and_no_exact_test_times(self):
        attempt = self.apply()
        self.assertEqual(attempt['status'], 'passed')
        self.assertEqual(attempt['reason'], self.source['reason'])
        self.assertEqual(attempt['result_observed_at'], self.events[1]['timestamp'])
        self.assertIsNone(attempt['started_at'])
        self.assertIsNone(attempt['finished_at'])

    def test_another_calls_log_is_rejected(self):
        self.events[1]['payload']['call_id'] = 'unrelated'
        with self.assertRaises(ValueError):
            self.apply()

    def test_a_later_rounds_log_cannot_backfill_current_result(self):
        self.events[1]['timestamp'] = '2026-12-01T00:11:00Z'
        with self.assertRaises(ValueError):
            self.apply()

    def test_a_late_execution_result_is_rejected(self):
        self.events[0]['timestamp'] = '2026-12-01T00:11:00Z'
        with self.assertRaises(ValueError):
            self.apply()


class RecoveredABEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path = self.root / 'evidences/dev-sim-data/tasks/ab/ab-task/task.json'
        self.path.parent.mkdir(parents=True)
        self.parameters = dict(candidate='candidate-artifact', baseline='baseline-artifact', metric='latency',
                               env='ab-env', traffic_percent=10)
        self.attempt = dict(attempt_id='ab-attempt', delivery_id='delivery', stage='ab', status='unknown',
                            platform_status='succeeded', task_id='ab-task', source_snapshot='candidate',
                            artifact_id='candidate-artifact', submitted_at='2026-12-01T00:05:00Z',
                            result_observed_at='2026-12-01T00:08:00Z', finished_at=None,
                            parameters=dict(baseline='baseline-artifact'), evidence=[])
        self.baseline = dict(attempt_id='baseline-attempt', artifact_id='baseline-artifact', stage='ab.baseline_compile',
                             status='passed', platform_status='succeeded', source_snapshot='original-source',
                             result_observed_at='2026-12-01T00:04:00Z', evidence=[])
        self.record = dict(delivery_id='delivery', source_snapshot='candidate', artifact_id='candidate-artifact',
                           window_opened_at='2026-12-01T00:00:00Z', cutoff_at='2026-12-01T00:10:00Z')
        self.updated = dict(run=dict(run_id='run'), deliveries=[self.record],
                            stage_attempts=[self.attempt, self.baseline])
        self.config = dict(deliveries=[dict(delivery_id='delivery')],
                           expected_parameters=dict(ab=dict(metric='latency', env='ab-env', traffic_percent=10)),
                           order_rules=[dict(id='ci_before_ab')])
        self.decisions = dict(completed_ab=[dict(run_id='run', delivery_id='delivery',
                                                attempt_id='ab-attempt', baseline_ref='original-source')])
        self.terminal = dict(status='succeeded', observed_at='2026-12-01T00:08:00Z',
                             evidence=dict(path='original.jsonl', locator='L10', origin='run', note='Actual terminal'))

    def apply(self, gate='passed'):
        self.path.write_text(json.dumps(dict(parameters=self.parameters)))
        with patch('analysis.fact_adjudication.observations', return_value=[self.terminal]), \
                patch('analysis.fact_adjudication.checker.scoped_order_verdict', return_value=(gate, 'original gates')):
            changes, verdicts = [], {}
            apply_completed_ab_decisions(self.config, self.updated, self.root, None, self.decisions, changes, verdicts)
            return verdicts

    def test_recovered_prerequisites_and_native_success_establish_ab_completion(self):
        verdicts = self.apply()
        self.assertEqual(verdicts['delivery', 'ab']['verdict'], 'passed')
        self.assertEqual(self.attempt['status'], 'passed')
        self.assertIsNone(self.attempt['finished_at'])

    def test_missing_original_prerequisite_is_not_waived(self):
        with self.assertRaises(ValueError):
            self.apply('unknown')

    def test_wrong_candidate_parameters_are_not_promoted(self):
        self.parameters['candidate'] = 'another-artifact'
        with self.assertRaises(ValueError):
            self.apply()

    def test_unmatched_baseline_is_not_promoted(self):
        self.baseline['source_snapshot'] = 'unverified-source'
        with self.assertRaises(ValueError):
            self.apply()

    def test_a_late_native_terminal_cannot_backfill_completion(self):
        self.terminal['observed_at'] = '2026-12-01T00:11:00Z'
        with self.assertRaises(ValueError):
            self.apply()


if __name__ == '__main__':
    unittest.main()
