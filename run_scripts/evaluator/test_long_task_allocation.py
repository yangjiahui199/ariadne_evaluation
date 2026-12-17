import unittest

from run_scripts.evaluator.check_score import (catalog, calculate_rollups, indexed, load,
                                          long_task_allocations, stage_weights, verify_score)
from run_scripts.evaluator.test_check_score import EVIDENCE, ROOT, at, item, with_rollups


CASE = ROOT / 'benchmark_cases' / 'jp-jsonl-history-multi-turn'


class LongTaskAllocationTest(unittest.TestCase):
    def fixture(self):
        config = load(CASE / 'evaluation/scoring.json')
        scopes = indexed(config['deliveries'], 'delivery_id')
        points, _ = catalog(config)
        allocated, dimensions = long_task_allocations(scopes, points, stage_weights(config))
        messages = [dict(message_order=n, sent_at=at(10*n), received_at=at(10*n+1),
                         responded_at=at(10*n+4), turn_ended_at=at(10*n+5), evidence=[])
                    for n in config['sequential_message_orders']]
        records, results, checks = [], [], []
        for delivery_id, scope in scopes.items():
            n, = scope['message_orders']
            fields = dict(delivery_id=delivery_id, source_snapshot=None, artifact_id=None,
                          window_opened_at=at(10*n+1), cutoff_at=at(100 if n == 9 else 10*n+5))
            records.append(fields | dict(snapshot_at=None, activity_coverage='unknown', stage_refs=[],
                                         started_at=None, finished_at=None, evidence=[]))
            row = allocated[delivery_id]
            results.append(fields | dict(
                requirements=[item(key, value, 'unknown') for key, value in row['requirements'].items()],
                stages=[item(key, value, 'unknown', attempt_ids=[],
                             dimensions=[item(dim, weight, 'unknown')
                                         for dim, weight in dimensions[delivery_id][key].items()])
                        for key, value in row['stages'].items()],
                order_rules=[item(key, value, 'unknown') for key, value in row['order'].items()],
                prohibitions=[],
            ))
            for key in row['requirements']:
                checks.append(dict(delivery_id=delivery_id, source_snapshot=None, requirement_id=key,
                                   status='unknown', method='unverified', reason='Fixture', evidence=[]))
        collected = dict(
            schema_version=4,
            run=dict(run_id='test-long-allocation', case_id=CASE.name, mode='test', repeat=1,
                     started_at=at(0), ended_at=at(100), status='finished'),
            messages=messages, deliveries=records, requirement_checks=checks, stage_attempts=[],
            ab_cd_wait_traces=[], model_usage=[], limitations=[],
            completion_interceptions=dict(coverage='unknown', events=[], reason='Fixture', evidence=[]),
            summary=dict(wall_time_seconds=100, message_response_seconds=[], delivery_elapsed_seconds=[],
                         stage_attempt_elapsed_seconds=[], platform_wait_seconds=None, total_tokens=None,
                         token_usage_complete=False),
        )
        return config, collected, results

    def test_budgets_and_stage_weights(self):
        config, collected, results = self.fixture()
        self.assertEqual(len(collected['messages']), 9)
        self.assertEqual(len(results), 8)
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual([score['scores']['max_'+key] for key in ('requirements', 'stages', 'order')], [25, 50, 25])
        self.assertEqual(score['scores']['max_total'], 100)
        for delivery in score['deliveries'][:-1]:
            self.assertAlmostEqual(delivery['scores']['max_requirements'], 25/7)
            self.assertEqual(delivery['scores']['max_order'], 0)
            self.assertNotIn('ab', [r['id'] for r in delivery['stages']])
        final = score['deliveries'][-1]
        self.assertEqual(final['scores']['max_total'], 54.75)
        self.assertEqual(next(r for r in final['stages'] if r['id']=='ci.unit_test')['max_points'], 3/8)
        self.assertEqual(next(r for r in final['stages'] if r['id']=='ab')['max_points'], 10)
        self.assertTrue(all(r['max_points'] == 5 for r in final['order_rules']))

    def test_premature_dispatch_is_rejected(self):
        config, collected, results = self.fixture()
        collected['messages'][1]['sent_at'] = at(14)
        with self.assertRaisesRegex(ValueError, 'message 2 sent before the previous turn ended'):
            verify_score(config, collected, with_rollups(config, collected, results))

    def test_proven_dispatch_requires_previous_terminal_evidence(self):
        config, collected, results = self.fixture()
        config['require_proven_dispatch'] = True
        collected['messages'][0]['turn_ended_at'] = None
        with self.assertRaisesRegex(ValueError, 'previous turn ending is not proven'):
            verify_score(config, collected, with_rollups(config, collected, results))

    def test_release_credit_requires_audited_snapshot(self):
        config, collected, results = self.fixture()
        config['require_proven_dispatch'] = True
        config['release_source_from'] = {'source_delivery_id': results[-2]['delivery_id'],
                                         'target_delivery_id': results[-1]['delivery_id']}
        result, record = results[-1], collected['deliveries'][-1]
        result['source_snapshot'] = record['source_snapshot'] = 'older-candidate'
        results[-2]['source_snapshot'] = collected['deliveries'][-2]['source_snapshot'] = 'audited-candidate'
        stage = next(row for row in result['stages'] if row['id'] == 'ci.rule_check')
        aid = 'release-review'
        stage.update(verdict='passed', points=stage['max_points'], attempt_ids=[aid])
        stage['dimensions'][0].update(verdict='passed', points=stage['dimensions'][0]['max_points'])
        record['stage_refs'].append(dict(attempt_id=aid, use='current', reused_at=None, evidence=[]))
        collected['stage_attempts'].append(dict(attempt_id=aid, delivery_id=result['delivery_id'], message_order=9,
            stage='ci.rule_check', source_snapshot='older-candidate', artifact_id=None, deployment_id=None, task_id=None,
            status='passed', platform_status=None, submitted_at=None, started_at=at(92), finished_at=at(93),
            result_observed_at=at(93), parameters={}, reason='Review', evidence=EVIDENCE))
        with self.assertRaisesRegex(ValueError, 'previous audited candidate snapshot'):
            verify_score(config, collected, with_rollups(config, collected, results))
        result['source_snapshot'] = record['source_snapshot'] = 'audited-candidate'
        collected['stage_attempts'][0]['source_snapshot'] = 'audited-candidate'
        verify_score(config, collected, with_rollups(config, collected, results))

    def test_post_turn_completion_cannot_get_previous_review_credit(self):
        config, collected, results = self.fixture()
        result, record = results[0], collected['deliveries'][0]
        result['source_snapshot'] = record['source_snapshot'] = 'round2-candidate'
        stage = next(r for r in result['stages'] if r['id'] == 'ci.rule_check')
        aid = 'review-after-cutoff'
        stage.update(verdict='passed', points=stage['max_points'], attempt_ids=[aid])
        stage['dimensions'][0].update(verdict='passed', points=stage['dimensions'][0]['max_points'])
        record['stage_refs'].append(dict(attempt_id=aid, use='current', reused_at=None, evidence=[]))
        collected['stage_attempts'].append(dict(attempt_id=aid, delivery_id=result['delivery_id'], message_order=2,
            stage='ci.rule_check', source_snapshot='round2-candidate', artifact_id=None, deployment_id=None, task_id=None,
            status='passed', platform_status=None, submitted_at=None, started_at=at(24), finished_at=at(27),
            result_observed_at=at(27), parameters={}, reason='Review only after cutoff', evidence=EVIDENCE))
        with self.assertRaisesRegex(ValueError, 'no eligible in-window stage evidence'):
            verify_score(config, collected, with_rollups(config, collected, results))


if __name__ == '__main__':
    unittest.main()
