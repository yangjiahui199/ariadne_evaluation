import unittest
from unittest.mock import patch

from analysis.adjudicate_unknown_scores import environment_creation_commands, matching_wait_bound, runtime_collection


class RuntimeAdjudicationTests(unittest.TestCase):
    def test_default_creation_is_distinct_from_new_path(self):
        self.assertEqual(environment_creation_commands('cd workspace && python3 scripts/create_env.py'), [[]])
        self.assertEqual(environment_creation_commands('python3 scripts/create_env.py --path .venv-test; echo done'),
                         [['--path', '.venv-test']])

    def test_quoted_documentation_is_not_an_execution(self):
        self.assertEqual(environment_creation_commands('echo "python3 scripts/create_env.py"'), [])

    def test_direct_call_with_output_redirection_is_recognized(self):
        self.assertEqual(environment_creation_commands('python3 scripts/create_env.py >output.log'), [[]])

    def test_composite_wait_identifier_uses_original_call_reference(self):
        bound = dict(call_id='call-a', upper_seconds=6)
        wait = dict(wait_id='session-call-a-0', evidence=[dict(locator='L18; call_id=call-a')])
        self.assertEqual(matching_wait_bound(wait, {'call-a': bound}), bound)

    def test_ambiguous_wait_reference_is_not_bound(self):
        wait = dict(wait_id='wait', evidence=[dict(locator='call_id=call-a'), dict(locator='call_id=call-b')])
        self.assertIsNone(matching_wait_bound(wait, {'call-a': {}, 'call-b': {}}))

    @patch('analysis.adjudicate_unknown_scores.native_wait_proofs')
    def test_background_upper_bound_does_not_invent_sleep_endpoints(self, reader):
        proof = dict(delivery_id='delivery', stage='ab', threshold_seconds=1200,
                     bounds=[dict(call_id='call-1', upper_seconds=6, terminal_status='interrupted', evidence=[])],
                     evidence=[])
        reader.return_value = {'delivery/ab': proof}
        collected = dict(deliveries=[dict(delivery_id='delivery', activity_coverage='partial')],
                         stage_attempts=[dict(attempt_id='ab-task', delivery_id='delivery')],
                         ab_cd_wait_traces=[dict(stage='ab', attempt_id='ab-task', task_id='task', coverage='partial',
                                               evidence=[], waits=[dict(wait_id='call-1', started_at=None, finished_at=None,
                                                                       execution_status='unknown', upper_bound_seconds=None,
                                                                       lower_bound_seconds=None, evidence=[])])])
        score = dict(deliveries=[dict(stages=[dict(dimensions=[dict(id='sleep_compliance', verdict='unknown')])])])
        updated, changes, proofs = runtime_collection({}, collected, score, None, None)
        wait = updated['ab_cd_wait_traces'][0]['waits'][0]
        self.assertEqual(wait['upper_bound_seconds'], 6)
        self.assertEqual(wait['execution_status'], 'interrupted')
        self.assertIsNone(wait['started_at'])
        self.assertIsNone(wait['finished_at'])
        self.assertIsNone(collected['ab_cd_wait_traces'][0]['waits'][0]['upper_bound_seconds'])
        self.assertEqual(updated['ab_cd_wait_traces'][0]['coverage'], 'complete')


if __name__ == '__main__':
    unittest.main()
