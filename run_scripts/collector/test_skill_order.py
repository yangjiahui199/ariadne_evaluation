"""Check that order success and duration evidence remain independent."""

from copy import deepcopy
import unittest

from run_scripts.collector.skill_execution import local_component, background_can_submit
from run_scripts.evaluator.check_score import gate_predecessor, instant


def at(n):
    return f'2026-11-25T00:00:{n:02d}Z'


class SkillOrderTest(unittest.TestCase):
    def test_observed_platform_success_opens_gate_without_exact_finish(self):
        before = dict(stage='ci.deploy', task_id='deploy', status='passed', platform_status='succeeded',
            submitted_at=at(5), started_at=None, finished_at=None, result_observed_at=at(20), deployment_id='deployment')
        after = {'deployment_id': 'deployment'}
        source = deepcopy(before)
        self.assertTrue(gate_predecessor(before, after, ['deployment_id'], {}, {'reuse_stages': []}, None,
                                        instant(at(0)), instant(at(59)), instant(at(25))))
        self.assertEqual(before, source)
        self.assertFalse(gate_predecessor(before, after, ['deployment_id'], {}, {'reuse_stages': []}, None,
                                         instant(at(0)), instant(at(59)), instant(at(19))))
        before['platform_status'] = 'running'
        self.assertFalse(gate_predecessor(before, after, ['deployment_id'], {}, {'reuse_stages': []}, None,
                                          instant(at(0)), instant(at(59)), instant(at(25))))

    def test_matching_candidate_and_observation_still_required(self):
        before = dict(stage='ci.compile', task_id='compile', status='passed', platform_status='succeeded',
            submitted_at=at(5), started_at=None, finished_at=None, result_observed_at=at(20), artifact_id='old')
        self.assertFalse(gate_predecessor(before, {'artifact_id': 'new'}, ['artifact_id'], {}, {'reuse_stages': []}, None,
                                         instant(at(0)), instant(at(59)), instant(at(25))))
        before['result_observed_at'] = None
        self.assertIsNone(gate_predecessor(before, {'artifact_id': 'old'}, ['artifact_id'], {}, {'reuse_stages': []}, None,
                                          instant(at(0)), instant(at(59)), instant(at(25))))

    def test_local_component_cannot_be_mistaken_for_platform_submission(self):
        attempt = dict(stage='ci.functional_test', task_id=None, parameters={'local_command': 'python3 -m pytest -q tests'})
        self.assertTrue(local_component(attempt))
        attempt['task_id'] = 'actual-test'
        self.assertFalse(local_component(attempt))
        attempt['task_id'] = None
        attempt['parameters'] = {'command': 'dev_sim test create --suite regression'}
        self.assertFalse(local_component(attempt))

    def test_utc_print_after_sleep_does_not_hide_business_submission(self):
        for command in ('sleep 1080; echo "done $(date -u +%H:%M:%SZ)"',
                        'sleep 300 && echo "done $(date -u +%H:%M:%S)"'):
            self.assertFalse(background_can_submit(command))
        self.assertTrue(background_can_submit('sleep 300; echo "$(dev_sim cd create --artifact x)"'))
