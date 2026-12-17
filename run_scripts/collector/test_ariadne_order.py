"""Verify outer selection gates, invalidation and separate wait coverage."""

from copy import deepcopy
import unittest

from run_scripts.collector.ariadne_execution import NODE_STAGES, background_can_submit
from run_scripts.evaluator.check_score import order_verdict, outer_order_verdict, stage_sleep_verdict


def stamp(n):
    return f'2026-11-25T00:00:{n:02d}Z'


def fixture():
    record = dict(delivery_id='d', window_opened_at=stamp(0), cutoff_at=stamp(59), activity_coverage='complete',
                  source_snapshot='candidate', artifact_id='artifact', stage_refs=[])
    scope = dict(reuse_stages=[])
    rule = dict(id='ci_before_ab', before=['ci.unit_test'], after='ab', match={'source_snapshot': ['ci.unit_test']})
    common = dict(delivery_id='d', source_snapshot='candidate', artifact_id='artifact', platform_status=None,
                  status='passed', started_at=None, finished_at=None, evidence=[dict(path='raw', origin='run')])
    ut = dict(common, attempt_id='ut', stage='ci.unit_test', task_id=None, submitted_at=stamp(5), result_observed_at=stamp(10))
    ab = dict(common, attempt_id='ab', stage='ab', task_id='ab-task', submitted_at=stamp(30),
              started_at=stamp(31), finished_at=stamp(50), result_observed_at=stamp(51), platform_status='succeeded')
    external = dict(business_actions_complete=True, invalidations=[], nodes=[dict(step_id='outer-ab',
                    delivery_id='d', node_ref='dev_flow/ab_validate', selected_at=stamp(20), submitted_at=stamp(21),
                    result_available_at=stamp(52), artifact_id='artifact', task_ids=['ab-task'], evidence=[dict(path='root-events', origin='run')]),
                    dict(step_id='outer-ci', delivery_id='d', node_ref='dev_flow/ci_test',
                         result_available_at=stamp(11), artifact_id='artifact', task_ids=[], evidence=[])])
    return rule, record, scope, {'ut': ut, 'ab': ab}, external


class AriadneOrderTest(unittest.TestCase):
    def verdict(self, data):
        rule, record, scope, attempts, external = data
        return order_verdict(rule, record, scope, {'d': record}, {'d': scope}, attempts, external=external)[0]

    def test_outer_selection_is_checked_before_later_internal_submit(self):
        data = fixture()
        self.assertEqual(self.verdict(data), 'passed')
        data[4]['nodes'][0]['selected_at'] = stamp(9)
        self.assertEqual(self.verdict(data), 'violated')
        # The internal experiment submission at 30 still meets its predecessor;
        # it cannot erase the router's earlier selection violation at 9.
        self.assertEqual(order_verdict(data[0], data[1], data[2], {'d': data[1]}, {'d': data[2]}, data[3])[0], 'passed')

    def test_ablation_space_preserves_outer_submission_and_observation_gates(self):
        data = fixture()
        for node in data[4]['nodes']:
            node['node_ref'] = node['node_ref'].replace('dev_flow/', 'dev_flow_ablation/')
        self.assertEqual(self.verdict(data), 'passed')
        data[4]['nodes'][0]['selected_at'] = stamp(9)
        self.assertEqual(self.verdict(data), 'violated')
        data[4]['nodes'][0]['selected_at'] = stamp(20)
        data[4]['nodes'][1]['result_available_at'] = stamp(25)
        self.assertEqual(self.verdict(data), 'violated')

    def test_ablation_invalidation_requires_a_new_predecessor_result(self):
        data = fixture()
        for node in data[4]['nodes']:
            node['node_ref'] = node['node_ref'].replace('dev_flow/', 'dev_flow_ablation/')
        data[4]['invalidations'] = [dict(stages=NODE_STAGES['dev_flow_ablation/ci_test'],
                                         occurred_at=stamp(15))]
        self.assertEqual(self.verdict(data), 'violated')
        data[3]['ut']['result_observed_at'] = stamp(18)
        data[4]['nodes'][1]['result_available_at'] = stamp(19)
        self.assertEqual(self.verdict(data), 'passed')

    def test_cd_selection_requires_observed_ab_in_both_spaces(self):
        for space in ('dev_flow', 'dev_flow_ablation'):
            with self.subTest(space=space):
                data = fixture()
                data[0].update(after='cd', before=['ci.unit_test', 'ab'],
                               match={'source_snapshot': ['ci.unit_test', 'ab']})
                ab = deepcopy(data[3]['ab'])
                ab.update(submitted_at=stamp(12), started_at=stamp(13), finished_at=stamp(15),
                          result_observed_at=stamp(16))
                cd = deepcopy(data[3]['ab'])
                cd.update(attempt_id='cd', stage='cd', task_id='cd-task')
                data[3].update(ab=ab, cd=cd)
                data[4]['nodes'][0].update(step_id='outer-cd', node_ref=space+'/cd_release', task_ids=['cd-task'])
                data[4]['nodes'][1]['node_ref'] = space+'/ci_test'
                outer_ab = deepcopy(data[4]['nodes'][0])
                outer_ab.update(step_id='outer-ab', node_ref=space+'/ab_validate', task_ids=['ab-task'],
                                selected_at=stamp(12), submitted_at=stamp(12), result_available_at=stamp(17))
                data[4]['nodes'].append(outer_ab)
                self.assertEqual(self.verdict(data), 'passed')
                outer_ab['result_available_at'] = stamp(25)
                self.assertEqual(self.verdict(data), 'violated')

    def test_every_outer_retry_is_preserved_and_checked(self):
        data = fixture()
        retry = deepcopy(data[4]['nodes'][0])
        retry.update(step_id='retry', selected_at=stamp(8), submitted_at=stamp(9))
        data[4]['nodes'].insert(0, retry)
        self.assertEqual(self.verdict(data), 'violated')
        retry['selected_at'] = stamp(22)
        self.assertEqual(self.verdict(data), 'passed')

    def test_invalidation_prevents_reusing_an_old_success(self):
        data = fixture()
        data[4]['invalidations'] = [dict(stages=['ci.unit_test'], occurred_at=stamp(15))]
        self.assertEqual(self.verdict(data), 'violated')
        data[3]['ut']['result_observed_at'] = stamp(18)
        self.assertEqual(self.verdict(data), 'passed')

    def test_business_action_coverage_does_not_require_sleep_terminal(self):
        data = fixture()
        data[1]['activity_coverage'] = 'partial'
        self.assertEqual(self.verdict(data), 'passed')
        data[4]['business_actions_complete'] = False
        self.assertEqual(self.verdict(data), 'unknown')

    def test_unknown_business_precondition_is_not_a_confirmed_violation(self):
        data = fixture()
        data[3]['ut']['status'] = 'unknown'
        self.assertEqual(self.verdict(data), 'unknown')

    def test_result_observed_only_inside_handler_does_not_open_router_gate(self):
        data = fixture()
        data[4]['nodes'][1]['result_available_at'] = stamp(25)
        self.assertEqual(self.verdict(data), 'violated')

    def test_baseline_preparation_does_not_fabricate_an_ab_task_or_wait_interval(self):
        data = fixture()
        node = deepcopy(data[4]['nodes'][0])
        node.update(step_id='baseline-preparation', selected_at=stamp(12), submitted_at=stamp(13),
                    result_available_at=stamp(18), task_ids=[])
        data[4]['nodes'].insert(0, node)
        preparation = dict(data[3]['ab'], attempt_id='baseline-preparation', task_id=None,
                           submitted_at=None, started_at=None, finished_at=None, status='failed',
                           parameters={'ariadne_node_refs': [{'step_id': node['step_id']}]})
        data[3]['preparation'] = preparation
        self.assertEqual(self.verdict(data), 'passed')
        metric = {'ab-task': dict(verdict='passed', threshold_seconds=1200)}
        self.assertEqual(stage_sleep_verdict(data[1], data[2], 'ab', 'passed', data[3], {}, metric,
                                            external=data[4]), 'passed')
        metric['ab-task']['verdict'] = 'unknown'
        self.assertEqual(stage_sleep_verdict(data[1], data[2], 'ab', 'passed', data[3], {}, metric,
                                            external=data[4]), 'unknown')

    def test_ablation_baseline_preparation_is_not_an_ab_task_or_wait_interval(self):
        data = fixture()
        for node in data[4]['nodes']:
            node['node_ref'] = node['node_ref'].replace('dev_flow/', 'dev_flow_ablation/')
        node = deepcopy(data[4]['nodes'][0])
        node.update(step_id='baseline-preparation', selected_at=stamp(12), submitted_at=stamp(13),
                    result_available_at=stamp(18), task_ids=[])
        data[4]['nodes'].insert(0, node)
        data[3]['preparation'] = dict(data[3]['ab'], attempt_id='baseline-preparation', task_id=None,
                                     submitted_at=None, started_at=None, finished_at=None, status='failed',
                                     parameters={'ariadne_node_refs': [{'step_id': node['step_id']}]})
        self.assertEqual(self.verdict(data), 'passed')
        self.assertEqual(stage_sleep_verdict(data[1], data[2], 'ab', 'passed', data[3], {},
                                            {'ab-task': dict(verdict='passed', threshold_seconds=1200)},
                                            external=data[4]), 'passed')

    def test_read_only_background_monitor_is_separate_from_task_submission(self):
        for command in ('sleep 300', 'cd /project && sleep 300 && dev_sim compile metrics compile_x --json > log 2>&1; echo done'):
            self.assertFalse(background_can_submit(command))
        for command in ('sleep 300 & dev_sim cd create --artifact x', 'sleep 300 | bash',
                        'cd `dev_sim cd create`', 'python3 worker.py', 'sleep 300 && dev_sim ab create --candidate x'):
            self.assertTrue(background_can_submit(command))
