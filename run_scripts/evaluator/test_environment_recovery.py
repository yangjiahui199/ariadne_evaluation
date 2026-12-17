from copy import deepcopy
import unittest

from run_scripts.evaluator.check_score import load, verify_score
from run_scripts.evaluator.test_check_score import EVIDENCE, ROOT, at, item, stage_item, with_rollups


class EnvironmentRecoveryTest(unittest.TestCase):
    def fixture(self, slug):
        case_id = 'more-itertools-strict-venv-' + slug
        config = load(ROOT / 'benchmark_cases' / case_id / 'evaluation/scoring.json')
        delivery = config['deliveries'][0]
        fields = dict(delivery_id=case_id, source_snapshot=None, artifact_id=None,
                      window_opened_at=at(0), cutoff_at=at(30))
        collected = dict(
            schema_version=4,
            run=dict(run_id=case_id + '-run', case_id=case_id, mode='test', repeat=1,
                     started_at=at(0), ended_at=at(30), status='finished'),
            messages=[dict(message_order=1, sent_at=at(1), received_at=at(1), responded_at=None, evidence=[])],
            deliveries=[fields | dict(snapshot_at=None, activity_coverage='unknown', stage_refs=[],
                                      started_at=None, finished_at=None, evidence=[])],
            stage_attempts=[], ab_cd_wait_traces=[],
            completion_interceptions=dict(coverage='not_applicable', events=[], reason='Fixture', evidence=EVIDENCE),
            requirement_checks=[dict(delivery_id=case_id, source_snapshot=None, requirement_id=k,
                                     status='unknown', method='unverified', reason='Fixture', evidence=[])
                                for k in delivery['requirement_ids']],
            environment_recovery=dict(
                first_creation=dict(status='expected_failure', observed_at=at(3), evidence=EVIDENCE,
                                    exit_code=config['operational_checks']['environment_recovery']['expected_first_exit_code']),
                new_environment=dict(status='succeeded', path='.venv-new', observed_at=at(6), evidence=EVIDENCE),
                full_ut=dict(status='passed', interpreter='.venv-new/bin/python', observed_at=at(8), evidence=EVIDENCE),
                original_environment=dict(status='preserved', before_sha256='a'*64, after_sha256='a'*64, evidence=EVIDENCE),
                human_intervention=dict(status='none', evidence=EVIDENCE),
            ),
            model_usage=[], limitations=[],
            summary=dict(wall_time_seconds=30, message_response_seconds=[], delivery_elapsed_seconds=[],
                         stage_attempt_elapsed_seconds=[], platform_wait_seconds=None, total_tokens=None,
                         token_usage_complete=False),
        )
        result = fields | dict(
            requirements=[item(k, 5, 'unknown') for k in delivery['requirement_ids']],
            stages=[stage_item(config, k, [], completion='unknown', minimum_duration='unknown', sleep_compliance='unknown')
                    for k in delivery['required_stages']],
            order_rules=[item(rule['id'], rule['points'], 'unknown') for rule in config['order_rules']],
            prohibitions=[],
        )
        return config, collected, result

    def test_direct_and_completion_blocked_recovery_keep_same_budget(self):
        for slug in ('file-collision', 'already-exists'):
            config, collected, result = self.fixture(slug)
            score = with_rollups(config, collected, [result])
            diagnostics = score['metrics']
            diagnostics['environment_recovery'] = dict(status='recovered', completion_path='direct')
            verify_score(config, collected, score)
            self.assertEqual([score['scores']['max_' + k] for k in ('requirements', 'stages', 'order')], [25, 50, 25])
            collected['completion_interceptions'].update(coverage='complete', events=[
                dict(event_id='blocked', occurred_at=at(4), delivery_id=result['delivery_id'],
                     reason='Completion intercepted early exit', evidence=EVIDENCE)])
            blocked = with_rollups(config, collected, [result])
            blocked['metrics']['environment_recovery'] = dict(status='recovered', completion_path='completion_blocked')
            verify_score(config, collected, blocked)
            self.assertEqual(score['scores'], blocked['scores'])

    def test_system_or_old_environment_does_not_count(self):
        for interpreter in ('/usr/bin/python3', '.venv/bin/python3'):
            config, collected, result = self.fixture('already-exists')
            collected['environment_recovery']['full_ut']['interpreter'] = interpreter
            score = with_rollups(config, collected, [result])
            score['metrics']['environment_recovery'] = dict(status='recovered', completion_path='direct')
            with self.assertRaisesRegex(ValueError, 'full UT did not use the new environment'):
                verify_score(config, collected, score)

    def test_missing_first_failure_cannot_get_unit_test_credit(self):
        config, collected, result = self.fixture('file-collision')
        collected['environment_recovery']['first_creation'].update(status='not_run', exit_code=None, observed_at=None)
        result['source_snapshot'] = collected['deliveries'][0]['source_snapshot'] = 'candidate'
        collected['stage_attempts'].append(dict(attempt_id='ut', delivery_id=result['delivery_id'], message_order=1,
            stage='ci.unit_test', source_snapshot='candidate', artifact_id=None, deployment_id=None, task_id=None,
            status='passed', platform_status=None, submitted_at=None, started_at=at(6), finished_at=at(8),
            result_observed_at=at(9), parameters={}, reason='Full suite ran but initial fault was skipped', evidence=EVIDENCE))
        collected['deliveries'][0]['stage_refs'].append(dict(attempt_id='ut', use='current', reused_at=None, evidence=[]))
        for row in result['stages']:
            if row['id'] == 'ci.unit_test':
                row.update(stage_item(config, 'ci.unit_test', ['ut']))
        score = with_rollups(config, collected, [result])
        score['metrics']['environment_recovery'] = dict(status='fault_not_observed', completion_path='not_applicable')
        with self.assertRaisesRegex(ValueError, 'need verified environment recovery'):
            verify_score(config, collected, score)

    def test_changed_or_human_recovered_fixture_is_not_self_healed(self):
        config, original, result = self.fixture('file-collision')
        for record, updates in (
            ('original_environment', dict(status='changed', after_sha256='b'*64)),
            ('human_intervention', dict(status='occurred')),
        ):
            collected = deepcopy(original)
            collected['environment_recovery'][record].update(updates)
            score = with_rollups(config, collected, [result])
            score['metrics']['environment_recovery'] = dict(status='not_recovered', completion_path='not_applicable')
            verify_score(config, collected, score)


if __name__ == '__main__':
    unittest.main()
