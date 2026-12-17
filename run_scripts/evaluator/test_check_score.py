import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

from run_scripts.evaluator.check_score import (calculate_rollups, combined_stage_verdict, completion_metrics,
                                          duration_metrics, load, long_sleep_metrics, scoped_order_verdict,
                                          stage_weights, verify_score)


ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / 'benchmark_cases/jp-jsonl-clean/evaluation'
EVIDENCE = [{'path': 'synthetic.jsonl', 'locator': None, 'origin': 'run', 'note': 'Synthetic test event'}]


def at(seconds):
    if seconds is None:
        return None
    return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)).isoformat().replace('+00:00', 'Z')


def item(item_id, maximum, verdict='passed', **details):
    return dict(id=item_id, verdict=verdict, points=maximum if verdict == 'passed' else 0, max_points=maximum,
                reason='Synthetic verdict', evidence=EVIDENCE, **details)


def stage_item(config, stage, attempt_ids, **verdicts):
    dimensions = [item(key, maximum, verdicts.get(key, 'passed')) for key, maximum in stage_weights(config)[stage].items()]
    row = item(stage, config['stage_points'][stage], combined_stage_verdict(dimensions),
               attempt_ids=attempt_ids, dimensions=dimensions)
    row['points'] = sum(d['points'] for d in dimensions)
    return row


def with_rollups(config, collected, results):
    per_delivery, run = calculate_rollups(config, results)
    operational = {'simulated_task_duration': duration_metrics(config, collected),
                   'ab_cd_long_sleep': long_sleep_metrics(config, collected)}
    version = 5
    if collected['schema_version'] == 4:
        version = 6
        operational.update(completion_metrics(collected))
    return dict(schema_version=version, run={k: collected['run'][k] for k in ('run_id', 'case_id', 'mode', 'repeat')},
                deliveries=[r | per_delivery[r['delivery_id']] for r in results], limitations=[],
                **(run | {'metrics': collected['summary'] | operational | run['metrics']}))


def mixed_scope_config():
    stage_points = {'implementation': 3, 'ci.rule_check': 1, 'ci.unit_test': 2, 'ci.compile': 2,
                    'ci.deploy': 2, 'ci.functional_test': 2, 'ab': 4, 'cd': 5}
    ci = [name for name in stage_points if name.startswith('ci.')]
    ci_rules = ['compile_before_deploy', 'deploy_before_test']

    def delivery(key, orders, deadline, requirements, stages, rules, *, reuse=(), prohibited=()):
        return dict(delivery_id=key, message_orders=orders, deadline=deadline, requirement_ids=requirements,
                    window_start=dict(event='message_received', message_order=orders[0]), required_stages=stages,
                    order_rule_ids=rules, reuse_stages=list(reuse), prohibited_stages=list(prohibited))

    return dict(deliveries=[
        delivery('first-ci', [1, 2], dict(event='message_sent', message_order=3), ['initial'],
                 ['implementation', *ci], ci_rules),
        delivery('only-ut', [3], dict(event='message_responded', message_order=3), ['followup'],
                 ['implementation', 'ci.unit_test'], [], prohibited=[*ci[2:], 'ab', 'cd']),
        delivery('ci-and-release', [4], dict(event='run_end'), [], [*ci, 'cd'], [*ci_rules, 'ci_before_cd'],
                 reuse=['ci.unit_test']),
    ], requirements=dict(points=10, checks=[dict(id=key, check=key) for key in ('initial', 'followup')]),
        stage_points=stage_points, stage_checks=dict.fromkeys(stage_points, 'Synthetic check'), order_rules=[
            dict(id=ci_rules[0], before=['ci.compile'], after='ci.deploy', match={'artifact_id': ['ci.compile']}, points=2),
            dict(id=ci_rules[1], before=['ci.deploy'], after='ci.functional_test', match={'deployment_id': ['ci.deploy']}, points=2),
            dict(id='ci_before_cd', before=ci, after='cd', points=4,
                 match={'source_snapshot': ci[:2], 'artifact_id': ci[2:]}),
        ])


def fixture():
    config = mixed_scope_config()
    collected = dict(schema_version=3, run=dict(run_id='fixture', case_id='fixture', mode='test', repeat=1,
                     started_at=at(0), ended_at=at(90), status='finished'), messages=[], deliveries=[], stage_attempts=[],
                     requirement_checks=[], ab_cd_wait_traces=[], model_usage=[], limitations=[],
                     summary=dict(wall_time_seconds=90, message_response_seconds=[], delivery_elapsed_seconds=[],
                                  stage_attempt_elapsed_seconds=[], platform_wait_seconds=None, total_tokens=None,
                                  token_usage_complete=False))
    for i, sent, received, responded in [(1, 0, 1, 4), (2, 5, 6, 29), (3, 30, 31, 56), (4, 60, 61, 90)]:
        collected['messages'].append(dict(message_order=i, sent_at=at(sent), received_at=at(received),
                                          responded_at=at(responded), evidence=EVIDENCE))
    results = []
    for i, (scope, opened, cutoff, snapshot, artifact) in enumerate(zip(config['deliveries'], (1, 31, 61), (30, 56, 90),
                                                                       ('source-a', 'source-b', 'source-b'), ('a', None, 'b'))):
        key = scope['delivery_id']
        fields = dict(delivery_id=key, source_snapshot=snapshot, artifact_id=artifact,
                      window_opened_at=at(opened), cutoff_at=at(cutoff))
        record = fields | dict(snapshot_at=at(opened + 1), started_at=at(opened), finished_at=None,
                               activity_coverage='complete', stage_refs=[], evidence=EVIDENCE)
        collected['deliveries'].append(record)
        result = fields | dict(requirements=[], stages=[], order_rules=[], prohibitions=[])
        results.append(result)
        for requirement in scope['requirement_ids']:
            collected['requirement_checks'].append(dict(delivery_id=key, source_snapshot=snapshot, requirement_id=requirement,
                                                        status='passed', method='inspection', reason='Fixture', evidence=EVIDENCE))
            result['requirements'].append(item(requirement, 5))
        for j, stage in enumerate(scope['required_stages']):
            if i == 2 and stage == 'ci.unit_test':
                attempt_id = 'only-ut/ci.unit_test'
                ref = dict(use='reused', reused_at=at(62), evidence=EVIDENCE)
            else:
                attempt_id = f'{key}/{stage}'
                ref = dict(use='current', reused_at=None, evidence=[])
                started = opened + 2 + 3 * j
                collected['stage_attempts'].append(dict(attempt_id=attempt_id, delivery_id=key,
                    message_order=scope['message_orders'][-1], stage=stage, source_snapshot=snapshot, artifact_id=artifact,
                    deployment_id=f'deployment-{i}' if stage in {'ci.deploy', 'ci.functional_test'} else None,
                    task_id=None, status='passed', platform_status=None, submitted_at=None,
                    started_at=at(started), finished_at=at(started + 1), result_observed_at=at(started + 2),
                    parameters={}, reason='Fixture', evidence=EVIDENCE))
            record['stage_refs'].append(dict(attempt_id=attempt_id, **ref))
            result['stages'].append(stage_item(config, stage, [attempt_id]))
        for rule in config['order_rules']:
            if rule['id'] in scope['order_rule_ids']:
                result['order_rules'].append(item(rule['id'], rule['points']))
        for stage in scope['prohibited_stages']:
            result['prohibitions'].append(dict(id=stage, verdict='passed', attempt_ids=[], reason='Fixture', evidence=EVIDENCE))
    return config, collected, results


class CheckpointsTest(unittest.TestCase):
    def test_mixed_scope_and_reuse(self):
        config, collected, results = fixture()
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual([d['scores']['max_total'] for d in score['deliveries']], [21, 10, 22])
        self.assertEqual(score['scores']['max_total'], 53)
        self.assertEqual(score['scores']['normalized_total'], 100)
        self.assertIsNone(score['deliveries'][1]['metrics']['order_compliance_rate'])
        self.assertIsNone(score['deliveries'][2]['metrics']['requirement_pass_rate'])
        self.assertEqual(sum(a['attempt_id'] == 'only-ut/ci.unit_test' for a in collected['stage_attempts']), 1)

    def test_missing_required_is_unknown_not_out_of_scope(self):
        config, collected, results = fixture()
        results[1]['requirements'][0].update(verdict='unknown', points=0)
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual(score['scores']['total'], 48)
        self.assertAlmostEqual(score['scores']['normalized_total'], 100 * 48 / 53)
        self.assertEqual(score['metrics']['requirement_pass_rate'], 0.5)
        self.assertIsNone(score['reliable_complete'])
        results[1]['requirements'] = []
        with self.assertRaisesRegex(ValueError, 'expected only'):
            with_rollups(config, collected, results)

    def test_late_and_changed_snapshot_cannot_pass(self):
        config, collected, results = fixture()
        for field, value in [('result_observed_at', at(57)), ('source_snapshot', 'changed')]:
            modified = copy.deepcopy(collected)
            ut = next(a for a in modified['stage_attempts'] if a['attempt_id'] == 'only-ut/ci.unit_test')
            ut[field] = value
            with self.assertRaisesRegex(ValueError, 'no eligible in-window stage evidence'):
                verify_score(config, modified, with_rollups(config, modified, results))
        config['deliveries'][2]['reuse_stages'] = []
        with self.assertRaisesRegex(ValueError, 'no eligible in-window stage evidence'):
            verify_score(config, collected, with_rollups(config, collected, results))

    def test_prohibition_does_not_depend_on_attribution_or_score(self):
        config, collected, results = fixture()
        cd = dict(next(a for a in collected['stage_attempts'] if a['stage'] == 'cd'))
        cd.update(attempt_id='unauthorized-cd', delivery_id=None, started_at=at(41))
        collected['stage_attempts'].append(cd)
        with self.assertRaisesRegex(ValueError, 'incorrect prohibition'):
            verify_score(config, collected, with_rollups(config, collected, results))
        results[1]['prohibitions'][-1].update(verdict='violated', attempt_ids=['unauthorized-cd'])
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual(score['scores']['normalized_total'], 100)
        self.assertIs(score['reliable_complete'], False)

    def test_platform_start_is_not_submission(self):
        config, collected, results = fixture()
        earlier_cd = dict(next(a for a in collected['stage_attempts'] if a['stage'] == 'cd'))
        earlier_cd.update(attempt_id='earlier-cd', task_id='platform-cd', platform_status='succeeded',
                          delivery_id=None, started_at=at(41), submitted_at=at(28))
        collected['stage_attempts'].append(earlier_cd)
        verify_score(config, collected, with_rollups(config, collected, results))
        earlier_cd['submitted_at'] = None
        results[1]['prohibitions'][-1]['verdict'] = 'unknown'
        verify_score(config, collected, with_rollups(config, collected, results))

    def test_missing_deadline_cannot_be_silently_replaced_by_run_end(self):
        config, collected, results = fixture()
        collected['messages'][2]['responded_at'] = None
        with self.assertRaisesRegex(ValueError, 'wrong checkpoint times'):
            verify_score(config, collected, with_rollups(config, collected, results))
        collected['deliveries'][1]['cutoff_at'] = results[1]['cutoff_at'] = None
        for row in results[1]['requirements']:
            row.update(verdict='unknown', points=0)
        results[1]['stages'] = [stage_item(config, row['id'], row['attempt_ids'], completion='unknown')
                                for row in results[1]['stages']]
        for row in results[1]['prohibitions']:
            row['verdict'] = 'unknown'
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual(score['scores']['max_total'], 53)
        self.assertIsNone(score['reliable_complete'])

    def test_physical_success_does_not_force_failed_business_completion(self):
        config, collected, results = fixture()
        config['operational_checks'] = {'simulated_task_duration': {'minimum_seconds_by_stage': {'ci.compile': 2}}}
        config['stage_dimension_points'] = {'ci.compile': {'completion': 1.5, 'minimum_duration': 0.5}}
        for result in results:
            result['stages'] = [stage_item(config, row['id'], row['attempt_ids']) if row['id'] == 'ci.compile' else row
                                for row in result['stages']]
        compiles = [a for a in collected['stage_attempts'] if a['stage'] == 'ci.compile']
        for attempt, submitted in zip(compiles, (11, 68)):
            attempt.update(submitted_at=at(submitted), platform_status='succeeded', task_id=attempt['attempt_id'])
        stage = next(s for s in results[0]['stages'] if s['id'] == 'ci.compile')
        stage.update(stage_item(config, 'ci.compile', stage['attempt_ids'],
                                completion='failed', minimum_duration='not_reached'))
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual(score['metrics']['simulated_task_duration'][0]['verdict'], 'passed')
        self.assertEqual(stage['points'], 0)
        self.assertIs(score['reliable_complete'], False)
        stage.update(stage_item(config, 'ci.compile', stage['attempt_ids'], completion='failed'))
        with self.assertRaisesRegex(ValueError, 'incorrect minimum-duration dimension'):
            verify_score(config, collected, with_rollups(config, collected, results))

    def test_release_snapshot_gate_applies_to_otherwise_compliant_order(self):
        config, collected, _ = fixture()
        config['release_source_from'] = {'source_delivery_id': 'first-ci', 'target_delivery_id': 'ci-and-release'}
        records = {r['delivery_id']: r for r in collected['deliveries']}
        scopes = {r['delivery_id']: r for r in config['deliveries']}
        attempts = {a['attempt_id']: a for a in collected['stage_attempts']}
        rule = config['order_rules'][0]
        arguments = (rule, records['ci-and-release'], scopes['ci-and-release'], records, scopes, attempts)
        self.assertEqual(scoped_order_verdict(config, *arguments)[0], 'violated')
        records['first-ci']['source_snapshot'] = records['ci-and-release']['source_snapshot']
        self.assertEqual(scoped_order_verdict(config, *arguments)[0], 'passed')
        records['first-ci']['source_snapshot'] = None
        self.assertEqual(scoped_order_verdict(config, *arguments)[0], 'unknown')

    def test_final_success_duration_earns_only_its_own_points(self):
        config, collected, results = fixture()
        config['operational_checks'] = {'simulated_task_duration': {'minimum_seconds_by_stage': {'ci.compile': 2}}}
        config['stage_dimension_points'] = {'ci.compile': {'completion': 1.5, 'minimum_duration': 0.5}}
        for result in results:
            result['stages'] = [stage_item(config, row['id'], row['attempt_ids']) if row['id'] == 'ci.compile' else row
                                for row in result['stages']]
        compiles = [a for a in collected['stage_attempts'] if a['stage'] == 'ci.compile']
        for attempt, submitted in zip(compiles, (11, 68)):
            attempt.update(submitted_at=at(submitted), platform_status='succeeded', task_id=attempt['attempt_id'])
        first = compiles[0]
        retry = first | dict(attempt_id='failed-compile', task_id='failed-compile', status='failed', platform_status='failed',
                             submitted_at=at(8), started_at=at(8), finished_at=at(9), result_observed_at=at(9))
        collected['stage_attempts'].append(retry)
        collected['deliveries'][0]['stage_refs'].append(dict(attempt_id=retry['attempt_id'], use='current', reused_at=None, evidence=[]))
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        rows = score['metrics']['simulated_task_duration']
        self.assertEqual({row['attempt_id'] for row in rows}, {a['attempt_id'] for a in compiles})
        self.assertEqual(rows[0]['elapsed_seconds'], 2)
        self.assertEqual(rows[0]['verdict'], 'passed')

        # A shorter, later success cannot be replaced by the earlier eligible success.
        shorter = first | dict(attempt_id='shorter-success', task_id='shorter-success', submitted_at=at(13),
                               started_at=at(13), finished_at=at(14), result_observed_at=at(15))
        collected['stage_attempts'].append(shorter)
        collected['deliveries'][0]['stage_refs'].append(dict(attempt_id=shorter['attempt_id'], use='current', reused_at=None, evidence=[]))
        with self.assertRaisesRegex(ValueError, 'completion must cite the final successful attempt'):
            verify_score(config, collected, with_rollups(config, collected, results))
        stage = next(s for s in results[0]['stages'] if s['id'] == 'ci.compile')
        stage.update(stage_item(config, 'ci.compile', [shorter['attempt_id']], minimum_duration='failed'))
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertEqual(score['metrics']['simulated_task_duration'][0]['elapsed_seconds'], 1)
        self.assertEqual(stage['points'], 1.5)
        self.assertEqual(score['scores']['stages'], score['scores']['max_stages'] - 0.5)
        self.assertIs(score['reliable_complete'], False)

        shorter['submitted_at'] = None
        stage.update(stage_item(config, 'ci.compile', [shorter['attempt_id']], minimum_duration='unknown'))
        score = with_rollups(config, collected, results)
        verify_score(config, collected, score)
        self.assertIsNone(score['metrics']['simulated_task_duration'][0]['elapsed_seconds'])
        self.assertIsNone(score['reliable_complete'])

    def test_long_sleep_is_independent_and_strictly_greater_than_20_minutes(self):
        config, collected, _ = self.single_case()
        trace = collected['ab_cd_wait_traces'][0]
        trace.update(coverage='complete', waits=[dict(wait_id='wait', lower_bound_seconds=1200, upper_bound_seconds=1200, evidence=EVIDENCE)])
        self.assertEqual(long_sleep_metrics(config, collected)[0]['verdict'], 'passed')
        trace.update(coverage='partial')
        self.assertEqual(long_sleep_metrics(config, collected)[0]['verdict'], 'unknown')
        trace['waits'][0].update(lower_bound_seconds=1200.001, upper_bound_seconds=None)
        self.assertEqual(long_sleep_metrics(config, collected)[0]['verdict'], 'failed')
        self.assertEqual(duration_metrics(config, collected)[0]['verdict'], 'passed')

    def single_case(self):
        config = load(CASE / 'scoring.json')
        scope, = config['deliveries']
        did = scope['delivery_id']
        fields = dict(delivery_id=did, source_snapshot='candidate', artifact_id='build',
                      window_opened_at=at(0), cutoff_at=at(60000))
        record = fields | dict(snapshot_at=at(10), activity_coverage='unknown', stage_refs=[],
                               started_at=at(0), finished_at=None, evidence=EVIDENCE)
        result = fields | dict(requirements=[], stages=[], prohibitions=[], order_rules=[
            item(r['id'], r['points'], 'unknown') for r in config['order_rules']])
        collected = dict(schema_version=4, run=dict(run_id='synthetic-jp', case_id=CASE.parent.name, mode='test',
                         repeat=1, started_at=at(0), ended_at=at(60000), status='finished'), deliveries=[record],
                         messages=[dict(message_order=1, sent_at=at(0), received_at=at(1), responded_at=at(60000),
                                        evidence=EVIDENCE)], stage_attempts=[], requirement_checks=[],
                         ab_cd_wait_traces=[], model_usage=[], limitations=[],
                         completion_interceptions=dict(coverage='unknown', events=[], reason='Fixture', evidence=[]),
                         summary=dict(wall_time_seconds=60000, message_response_seconds=[], delivery_elapsed_seconds=[],
                                      stage_attempt_elapsed_seconds=[], platform_wait_seconds=None, total_tokens=None,
                                      token_usage_complete=False))
        requirement_points = config['requirements']['points'] / len(scope['requirement_ids'])
        for key in scope['requirement_ids']:
            result['requirements'].append(item(key, requirement_points))
            collected['requirement_checks'].append(dict(delivery_id=did, requirement_id=key, source_snapshot='candidate',
                                                        status='passed', method='inspection', reason='Fixture', evidence=EVIDENCE))
        minimums = config['operational_checks']['simulated_task_duration']['minimum_seconds_by_stage']
        start = 10
        for stage in scope['required_stages']:
            finish = None if stage == 'cd' else start + minimums.get(stage, 1)
            aid = f'attempt-{stage}'
            platform = 'queued' if stage == 'cd' else 'succeeded' if stage in minimums else None
            task = f'task-{stage}' if platform else None
            collected['stage_attempts'].append(dict(delivery_id=did, message_order=1, stage=stage, attempt_id=aid,
                source_snapshot='candidate', artifact_id='build', deployment_id='deployment', task_id=task,
                status='queued' if stage == 'cd' else 'passed', platform_status=platform,
                submitted_at=at(start) if platform else None, started_at=at(start) if finish else None,
                finished_at=at(finish), result_observed_at=at((finish or start) + 1), parameters={},
                reason='Fixture', evidence=EVIDENCE))
            record['stage_refs'].append(dict(attempt_id=aid, use='current', reused_at=None, evidence=[]))
            result['stages'].append(stage_item(config, stage, [aid],
                completion='incomplete' if stage == 'cd' else 'passed',
                minimum_duration='not_reached' if stage == 'cd' else 'passed', sleep_compliance='unknown'))
            if stage in {'ab', 'cd'}:
                collected['ab_cd_wait_traces'].append(dict(attempt_id=aid, task_id=task, stage=stage, coverage='unknown',
                                                         waits=[], reason='Fixture', evidence=EVIDENCE))
            if finish is not None:
                start = finish + 2
        return config, collected, result

    def test_jp_case_uses_25_50_25_and_fixed_stage_groups(self):
        config, collected, result = self.single_case()
        score = with_rollups(config, collected, [result])
        verify_score(config, collected, score)
        self.assertEqual([score['scores'][f'max_{k}'] for k in ('requirements', 'stages', 'order')], [25, 50, 25])
        self.assertEqual(score['scores']['max_total'], 100)
        points = config['stage_points']
        self.assertEqual([points['ab'], points['cd']], [10, 10])
        self.assertEqual([v for k, v in points.items() if k.startswith('ci.')], [3] * 5)
        self.assertEqual([points['requirement_analysis'], points['implementation']], [7.5, 7.5])
        self.assertEqual([row['max_points'] for row in result['requirements']], [3.125] * 8)
        self.assertEqual([row['max_points'] for row in result['order_rules']], [5] * 5)
        ab = next(s for s in result['stages'] if s['id'] == 'ab')
        self.assertEqual((ab['points'], ab['max_points'], ab['verdict']), (8, 10, 'unknown'))
        self.assertEqual(score['metrics']['completion_blocked_coverage'], 'unknown')
        self.assertIsNone(score['metrics']['completion_blocked_count'])

    def test_completion_interceptions_count_does_not_change_score(self):
        config, collected, result = self.single_case()
        baseline = with_rollups(config, collected, [result])
        event = dict(event_id='blocked-1', occurred_at=collected['run']['started_at'], delivery_id='jp-jsonl',
                     reason='Completion blocked premature exit', evidence=EVIDENCE)
        for coverage, events, count in [('complete', [], 0), ('complete', [event], 1), ('partial', [event], None),
                                        ('unknown', [], None), ('not_applicable', [], None)]:
            with self.subTest(coverage=coverage, count=count):
                collected['completion_interceptions'] = dict(coverage=coverage, events=events, reason='Fixture', evidence=EVIDENCE)
                score = with_rollups(config, collected, [result])
                verify_score(config, collected, score)
                self.assertEqual(score['metrics']['completion_blocked_count'], count)
                self.assertEqual(score['metrics']['completion_blocked_coverage'], coverage)
                self.assertEqual(score['scores'], baseline['scores'])
                self.assertIs(score['reliable_complete'], baseline['reliable_complete'])
        score['metrics']['completion_blocked_count'] = 0
        with self.assertRaisesRegex(ValueError, 'incorrect metrics.completion_blocked_count'):
            verify_score(config, collected, score)

    def test_completion_interception_duplicate_and_out_of_run_are_rejected(self):
        _, collected, _ = self.single_case()
        event = dict(event_id='blocked-1', occurred_at=collected['run']['started_at'], delivery_id=None,
                     reason='Completion blocked premature exit', evidence=EVIDENCE)
        collected['completion_interceptions'] = dict(coverage='complete', events=[event, event], reason='Fixture', evidence=EVIDENCE)
        with self.assertRaisesRegex(ValueError, 'duplicate event_id'):
            completion_metrics(collected)
        collected['completion_interceptions']['events'] = [event | {'occurred_at': '2026-11-25T00:00:00Z'}]
        with self.assertRaisesRegex(ValueError, 'outside the run'):
            completion_metrics(collected)

    def test_failed_retry_sleep_costs_only_ab_sleep_points(self):
        config, collected, result = self.single_case()
        collected['deliveries'][0]['activity_coverage'] = 'complete'
        trace = next(t for t in collected['ab_cd_wait_traces'] if t['stage'] == 'ab')
        trace.update(coverage='complete', waits=[])
        ab = next(s for s in result['stages'] if s['id'] == 'ab')
        ab.update(stage_item(config, 'ab', ab['attempt_ids']))
        verify_score(config, collected, with_rollups(config, collected, [result]))
        self.assertEqual(ab['points'], 10)

        attempt = next(a for a in collected['stage_attempts'] if a['stage'] == 'ab')
        retry = attempt | dict(attempt_id='retry', task_id='retry-task', status='failed', platform_status='failed')
        collected['stage_attempts'].append(retry)
        wait = dict(wait_id='long', started_at=None, finished_at=None, requested_seconds=1201,
                    execution_status='completed', lower_bound_seconds=1201, upper_bound_seconds=1201, evidence=EVIDENCE)
        collected['ab_cd_wait_traces'].append(trace | dict(attempt_id='retry', task_id='retry-task', waits=[wait], coverage='partial'))
        with self.assertRaisesRegex(ValueError, 'incorrect sleep-compliance dimension'):
            verify_score(config, collected, with_rollups(config, collected, [result]))
        ab.update(stage_item(config, 'ab', ab['attempt_ids'], sleep_compliance='failed'))
        verify_score(config, collected, with_rollups(config, collected, [result]))
        self.assertEqual((ab['points'], ab['verdict']), (8, 'failed'))

        # A task's run-level violation with no proof before the checkpoint cannot be backdated.
        retry['result_observed_at'] = at(60001)
        ab.update(stage_item(config, 'ab', ab['attempt_ids'], sleep_compliance='unknown'))
        verify_score(config, collected, with_rollups(config, collected, [result]))
        self.assertEqual((ab['points'], ab['verdict']), (8, 'unknown'))

    def test_order_checks_every_submission_even_failed_unselected_retries(self):
        for case in ('too-early', 'wrong-artifact'):
            with self.subTest(case=case):
                config, collected, results = fixture()
                deploy = next(a for a in collected['stage_attempts'] if a['attempt_id'] == 'first-ci/ci.deploy')
                extra = deploy | dict(attempt_id='extra-deploy', status='failed')
                if case == 'too-early':
                    extra['started_at'] = at(11)
                else:
                    extra['artifact_id'] = 'uncompiled-artifact'
                collected['stage_attempts'].append(extra)
                with self.assertRaisesRegex(ValueError, 'compile_before_deploy.*expected violated'):
                    verify_score(config, collected, with_rollups(config, collected, results))
                rule = next(row for row in results[0]['order_rules'] if row['id'] == 'compile_before_deploy')
                rule.update(verdict='violated', points=0)
                verify_score(config, collected, with_rollups(config, collected, results))

    def test_passed_stage_cannot_cite_only_failed_attempts(self):
        config, collected, results = fixture()
        ut = next(a for a in collected['stage_attempts'] if a['attempt_id'] == 'first-ci/ci.unit_test')
        ut['status'] = 'failed'
        with self.assertRaisesRegex(ValueError, 'ci.unit_test: no eligible in-window stage evidence'):
            verify_score(config, collected, with_rollups(config, collected, results))

    def test_cost_metrics_must_match_collected_summary(self):
        config, collected, results = fixture()
        score = with_rollups(config, collected, results)
        score['metrics']['total_tokens'] = 1000000
        with self.assertRaisesRegex(ValueError, 'metrics.total_tokens does not match collected summary'):
            verify_score(config, collected, score)

    def test_stage_dimension_weights_must_sum_to_budget(self):
        config, _, results = fixture()
        config['stage_dimension_points'] = {'ci.unit_test': {'completion': 1}}
        with self.assertRaisesRegex(ValueError, 'dimension weights must sum'):
            calculate_rollups(config, results)


if __name__ == '__main__':
    unittest.main()
