"""Regression checks for factual consistency and source integrity."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from run_scripts.collector.facts import calculated_summary, locator_lines, validate_evidence, validate_facts
from run_scripts.evaluator.check_score import instant, supports_stage, gate_predecessor
from run_scripts.runner.postprocess import tree_signature
from run_scripts.runner.run import RunError


def at(n):
    return f'2026-11-25T00:00:{n:02d}Z'


def example():
    report = dict(run=dict(started_at=at(0), ended_at=at(50)),
                  messages=[dict(message_order=1, sent_at=at(1), responded_at=at(45))],
                  deliveries=[dict(delivery_id='d', source_snapshot='candidate', started_at=at(2), finished_at=at(40))],
                  requirement_checks=[dict(delivery_id='d', source_snapshot='candidate', status='passed', evidence=[{}])],
                  stage_attempts=[dict(attempt_id='ut', stage='ci.unit_test', delivery_id='d', task_id=None,
                                       source_snapshot='candidate', artifact_id=None, status='passed', platform_status=None,
                                       submitted_at=at(10), started_at=at(11), finished_at=at(15), result_observed_at=at(16),
                                       evidence=[dict(origin='run')])],
                  model_usage=[dict(session_id='s', call_id='turn/response', usage_scope='call', input_tokens=9, output_tokens=2)],
                  summary=dict(token_usage_complete=True))
    report['summary'].update(calculated_summary(report))
    return report


class FactsTest(unittest.TestCase):
    def test_incorrect_totals_snapshots_and_terminal_times_are_rejected(self):
        for name in ('total', 'snapshot', 'cutoff', 'order', 'platform'):
            with self.subTest(name=name):
                report = example()
                if name == 'total':
                    report['summary']['total_tokens'] = 1
                elif name == 'snapshot':
                    report['requirement_checks'][0]['source_snapshot'] = 'different'
                elif name == 'cutoff':
                    report['stage_attempts'][0].update(finished_at=at(55), result_observed_at=at(56))
                elif name == 'order':
                    report['stage_attempts'][0]['started_at'] = at(9)
                else:
                    report['stage_attempts'][0].update(task_id='platform', platform_status='running')
                with self.assertRaises(RunError):
                    validate_facts(report)
        validate_facts(example())

    def test_parallel_platform_wait_uses_union_and_cuts_unfinished_task(self):
        report = example()
        a = report['stage_attempts'][0]
        a.update(task_id='one', submitted_at=at(10), finished_at=at(30))
        report['stage_attempts'].append(dict(a, attempt_id='two', task_id='two', submitted_at=at(20), finished_at=None))
        self.assertEqual(calculated_summary(report)['platform_wait_seconds'], 40)

    def test_source_locations_and_content_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'evidences').mkdir()
            path = root/'evidences/raw.jsonl'
            path.write_text('{}\n{}\n')
            ref = dict(path='evidences/raw.jsonl', origin='run', locator='L2; call_id=call_999999', note='original event')
            validate_evidence(ref, root)
            self.assertEqual(locator_lines(ref['locator']), {2})
            ref['locator'] = 'L999999999'
            with self.assertRaisesRegex(RunError, 'outside file'):
                validate_evidence(ref, root)
            first = tree_signature(root/'evidences')
            path.write_text('{"changed":true}\n{}\n')
            self.assertNotEqual(first, tree_signature(root/'evidences'))
            path.unlink()
            self.assertNotEqual(first, tree_signature(root/'evidences'))

    def test_business_completion_and_gate_do_not_require_exact_local_duration(self):
        report = example()
        attempt = report['stage_attempts'][0]
        attempt.update(submitted_at=None, started_at=None, finished_at=None)
        delivery = dict(delivery_id='d', source_snapshot='candidate', artifact_id=None)
        scope = dict(reuse_stages=[])
        reference = dict(use='current', reused_at=None)
        self.assertTrue(supports_stage(delivery, scope, reference, attempt, instant(at(0)), instant(at(50))))
        after = dict(source_snapshot='candidate')
        self.assertTrue(gate_predecessor(attempt, after, ['source_snapshot'], delivery, scope, None,
                                        instant(at(0)), instant(at(50)), instant(at(20))))
        self.assertFalse(gate_predecessor(attempt, after, ['source_snapshot'], delivery, scope, None,
                                         instant(at(0)), instant(at(50)), instant(at(15))))
        attempt['source_snapshot'] = 'different'
        self.assertFalse(supports_stage(delivery, scope, reference, attempt, instant(at(0)), instant(at(50))))
