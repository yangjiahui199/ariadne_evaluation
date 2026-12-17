from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import close_waits, reconcile_cost, sleeps
from cost_audit import cumulative_deltas
import apply as closure_apply
from run_scripts.evaluator import test_evaluate as fixtures
from run_scripts.evaluator.evaluate import read_inputs
from run_scripts.collector.collect import Job
from run_scripts.runner.postprocess import file_signature, tree_signature


def at(seconds):
    from datetime import datetime, timedelta, timezone
    return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)).isoformat().replace('+00:00', 'Z')


def fixture():
    task = dict(task_id='cd-1', attempt_id='attempt-1', stage='cd', delivery_id='delivery-1',
                submitted_at=at(0), result_observed_at=at(2000))
    wait = dict(wait_id='session-call-1-0', started_at=None, finished_at=None, requested_seconds=570,
                execution_status='completed', lower_bound_seconds=570, upper_bound_seconds=None,
                evidence=[dict(origin='run', path='raw.jsonl', locator='L1; call_id=call-1', note='raw call')])
    report = dict(run=dict(started_at=at(0), ended_at=at(3000)),
                  deliveries=[dict(delivery_id='delivery-1', activity_coverage='complete')],
                  stage_attempts=[task], ab_cd_wait_traces=[dict(task_id='cd-1', attempt_id='attempt-1',
                  stage='cd', coverage='partial', reason='old gap', waits=[wait], evidence=[])])
    record = dict(session_id='session', call_id='call-1', name='Bash', command='sleep 570 && dev_sim cd metrics cd-1',
                  submitted_at=at(10), started_at=at(10), finished_at=at(580.936), result_observed_at=at(581),
                  status='completed', exit_code=0, conflicts=[], observations=[dict(path='raw.jsonl', line=2)],
                  evidence=dict(started_at=[dict(path='raw.jsonl', line=1)], finished_at=[dict(path='raw.jsonl', line=2)]))
    return report, dict(records=[record], limitations=[])


class WaitingEvidenceTest(unittest.TestCase):
    def test_existing_wait_is_bounded_by_actual_foreground_command(self):
        report, index = fixture()
        result = close_waits(report, index, dict(business_actions_complete=True), 'proof.json')
        wait = report['ab_cd_wait_traces'][0]['waits'][0]
        self.assertAlmostEqual(wait['upper_bound_seconds'], 570.936)
        self.assertIsNone(wait['started_at'])
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'complete')
        self.assertEqual(result['bounds_updated'], 1)

    def test_requested_seconds_without_actual_lifecycle_remain_unknown(self):
        report, index = fixture()
        index['records'][0].update(started_at=None, finished_at=None, result_observed_at=None, status='running')
        close_waits(report, index, None, 'proof.json')
        self.assertIsNone(report['ab_cd_wait_traces'][0]['waits'][0]['upper_bound_seconds'])
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'partial')

    def test_async_progress_return_is_not_sleep_completion(self):
        report, index = fixture()
        index['records'][0].update(finished_at=None, result_observed_at=at(20), status='running', exit_code=None)
        close_waits(report, index, None, 'proof.json')
        self.assertIsNone(report['ab_cd_wait_traces'][0]['waits'][0]['upper_bound_seconds'])
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'partial')

    def test_async_bound_preserves_original_background_completion_proof(self):
        report, index = fixture()
        original = deepcopy(report['ab_cd_wait_traces'])
        original[0]['waits'][0].update(lower_bound_seconds=0, upper_bound_seconds=140)
        report['ab_cd_wait_traces'][0]['waits'][0].update(lower_bound_seconds=0, upper_bound_seconds=120)
        report['ab_cd_wait_traces'][0]['waits'][0]['evidence'].append(dict(note='原始工具实际生命周期', locator='L1', path='raw.jsonl', origin='run'))
        index['records'][0].update(finished_at=None, result_observed_at=at(20), status=None, exit_code=None)
        result = close_waits(report, index, None, 'proof.json', baseline_traces=original)
        self.assertEqual(report['ab_cd_wait_traces'][0]['waits'][0]['upper_bound_seconds'], 140)
        self.assertEqual(result['asynchronous_bounds_restored'], 1)

    def test_full_trace_is_required_even_with_valid_duration(self):
        report, index = fixture()
        close_waits(report, index, dict(business_actions_complete=False), 'proof.json')
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'partial')

    def test_conflicting_process_clock_uses_unambiguous_dispatch_and_return(self):
        report, index = fixture()
        index['records'][0].update(started_at=at(500), conflicts=['conflicting started_at: first / last'])
        close_waits(report, index, None, 'proof.json')
        self.assertEqual(report['ab_cd_wait_traces'][0]['waits'][0]['upper_bound_seconds'], 571)

    def test_conflicting_dispatch_cannot_supply_a_waiting_bound(self):
        report, index = fixture()
        index['records'][0]['conflicts'] = ['conflicting submitted_at: first / last']
        close_waits(report, index, None, 'proof.json')
        self.assertIsNone(report['ab_cd_wait_traces'][0]['waits'][0]['upper_bound_seconds'])

    def test_ambiguous_tasks_are_not_arbitrarily_assigned(self):
        report, index = fixture()
        report['stage_attempts'].append(report['stage_attempts'][0] | dict(task_id='ab-2', attempt_id='attempt-2', stage='ab'))
        index['records'][0]['command'] = 'sleep 570'
        result = close_waits(report, index, None, 'proof.json')
        self.assertTrue(all(t['gaps'] for t in result['tasks']))
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'partial')

    def test_background_loop_and_interpreter_waits_are_not_certified(self):
        for command in ['sleep 570 &', 'while true; do sleep 570; done', 'python3 -c "import time; time.sleep(570)"']:
            report, index = fixture()
            index['records'][0]['command'] = command + ' # cd-1'
            close_waits(report, index, None, 'proof.json')
            self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'partial')

    def test_unknown_python_file_and_heredoc_are_not_declared_wait_free(self):
        for command in ['python3 monitor.py', 'python3 - <<PY\nimport time\ntime.sleep(1800)\nPY\n']:
            report, index = fixture()
            previous = deepcopy(report['ab_cd_wait_traces'])
            report['ab_cd_wait_traces'][0].update(coverage='complete', waits=[])
            index['records'][0]['command'] = command
            close_waits(report, index, None, 'proof.json', baseline_traces=previous)
            self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'partial')

    def test_json_query_parser_does_not_hide_another_wait(self):
        report, index = fixture()
        index['records'][0]['command'] = "sleep 570 && dev_sim cd metrics cd-1 | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get(\"status\"))'"
        close_waits(report, index, None, 'proof.json')
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'complete')

    def test_local_json_file_inspection_does_not_hide_a_wait(self):
        report, index = fixture()
        index['records'].append(index['records'][0] | dict(call_id='json-reader', command="python3 -c 'import json; d=json.load(open(\"task.json\")); print(d.get(\"status\"))'"))
        close_waits(report, index, None, 'proof.json')
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'complete')

    def test_polling_without_sleep_needs_explicit_complete_coverage(self):
        report, index = fixture()
        report['ab_cd_wait_traces'] = []
        index['records'][0]['command'] = 'dev_sim cd metrics cd-1'
        close_waits(report, index, None, 'proof.json')
        self.assertEqual(report['ab_cd_wait_traces'][0]['coverage'], 'complete')
        self.assertEqual(report['ab_cd_wait_traces'][0]['waits'], [])

    def test_sleep_in_heredoc_is_data_and_newline_sleep_is_detected(self):
        self.assertEqual(sleeps("cat <<'EOF'\nsleep 500\nEOF\n")[0], [])
        self.assertEqual(sleeps('cd work\nsleep 500\nquery')[0], [500])

    def test_known_long_wait_violation_is_not_erased(self):
        report, index = fixture()
        report['ab_cd_wait_traces'][0]['waits'][0]['lower_bound_seconds'] = 1300
        close_waits(report, index, None, 'proof.json')
        self.assertEqual(report['ab_cd_wait_traces'][0]['waits'][0]['lower_bound_seconds'], 1300)


class CostEvidenceTest(unittest.TestCase):
    def test_runtime_cumulative_prefix_and_reused_session_are_not_new_cost(self):
        def usage(sid, tokens):
            return dict(counted=True, agent_session_id=sid, usage_scope='turn_total', usage=dict(input_tokens=tokens, output_tokens=0))
        result = cumulative_deltas([(1, usage('first', 10)), (1, usage('first', 30)),
                                    (2, usage('first', 30)), (2, usage('second', 5)), (2, usage('second', 15))])
        self.assertEqual(result['record_sums'], {1:40, 2:50})
        self.assertEqual(result['corrected_deltas'], {1:30, 2:15})
        self.assertEqual(sum(result['session_final_totals'].values()), 45)

    def test_reset_cumulative_counter_is_not_assumed_to_be_additional_cost(self):
        result = cumulative_deltas([(1, dict(counted=True, agent_session_id='s', usage_scope='turn_total', usage=dict(input_tokens=30, output_tokens=0))),
                                    (2, dict(counted=True, agent_session_id='s', usage_scope='turn_total', usage=dict(input_tokens=5, output_tokens=0)))])
        self.assertEqual(len(result['counter_resets']), 1)
        self.assertNotIn(2, result['corrected_deltas'])

    def test_top_level_usage_record_matches_existing_ledger(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/'evidences/trae/sessions/rollout-test.jsonl'
            path.parent.mkdir(parents=True)
            path.write_text('\n'.join(json.dumps(e) for e in [
                dict(type='session_meta', payload=dict(id='session')),
                dict(type='token_usage_record', timestamp=at(5), payload=dict(
                    usage=dict(input_tokens=10, output_tokens=2), thread_token_usage=dict(input_tokens=10, output_tokens=2)))
            ])+'\n')
            report = dict(run=dict(started_at=at(0), ended_at=at(10)), model_usage=[dict(session_id='session', input_tokens=10, output_tokens=2,
                          evidence=[dict(path=str(path.relative_to(root)), locator='L2')])], summary=dict(token_usage_complete=True))
            result, _ = reconcile_cost(root, report)
            self.assertEqual(result['raw_ledger_rows_matched'], 1)
            self.assertEqual(result['matched_sessions'], 1)

    def test_matched_archived_totals_do_not_fabricate_full_billing_coverage(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/'evidences/trae/sessions/rollout-test.jsonl'
            path.parent.mkdir(parents=True)
            path.write_text('\n'.join(json.dumps(e) for e in [
                dict(type='session_meta', payload=dict(id='session')),
                dict(timestamp=at(5), payload=dict(type='token_count', info=dict(total_token_usage=dict(input_tokens=10, output_tokens=2))))
            ])+'\n')
            report = dict(run=dict(started_at=at(0), ended_at=at(10)), model_usage=[dict(session_id='session', input_tokens=10, output_tokens=2)],
                          summary=dict(token_usage_complete=False))
            before = deepcopy(report)
            result, _ = reconcile_cost(root, report)
            self.assertEqual(result['known_tokens'], 12)
            self.assertEqual(result['matched_sessions'], 1)
            self.assertFalse(result['token_usage_complete'])
            self.assertEqual(report, before)


class PublicationTest(unittest.TestCase):
    def fixture(self):
        fixture = fixtures.EvaluatorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        root = fixture.repeat()
        fixture.prepare_scores(root)
        marker = fixtures.read(root/'collection/success.json')
        marker['provenance'] = dict(collection_sha256='older-reviewed-output')
        fixtures.write(root/'collection/success.json', marker)
        job = Job(root, root.parent.parent.name, root.parent.name, 1)
        inputs = read_inputs(job, root/'collection/success.json')
        (root/'evaluation').mkdir()
        fixtures.write(root/'evaluation/score.json', fixtures.read(root/'evidences/fake-score.json'))
        score = fixtures.read(root/'evaluation/score.json')
        fixtures.write(root/'evaluation/success.json', dict(schema_version='benchmark.evaluation.v1', status='success',
                       run=score['run'], output_file='score.json', provenance=inputs.provenance,
                       sha256=file_signature(root/'evaluation/score.json')))
        return fixture, root

    def test_late_score_validation_failure_restores_markers_and_proofs(self):
        fixture, root = self.fixture()
        before = {p:file_signature(root/p) for p in closure_apply.FILES}
        proof_before = tree_signature(root/'collection/verification')
        audit = fixture.root/'audit'
        with patch.object(closure_apply, 'AUDIT', audit), patch.object(closure_apply, 'check_score_evidence', side_effect=ValueError('late validation failure')):
            result = closure_apply.one(root)
        self.assertEqual(result['status'], 'failed')
        self.assertTrue(result['rolled_back'])
        self.assertEqual({p:file_signature(root/p) for p in before}, before)
        self.assertEqual(tree_signature(root/'collection/verification'), proof_before)
        self.assertEqual(fixtures.read(root/'collection/success.json')['provenance']['collection_sha256'], 'older-reviewed-output')

    def test_provenance_migration_keeps_prior_hash_and_business_verdicts(self):
        fixture, root = self.fixture()
        before = fixtures.read(root/'evaluation/score.json')
        with patch.object(closure_apply, 'AUDIT', fixture.root/'audit'):
            result = closure_apply.one(root)
        self.assertEqual(result['status'], 'validated')
        marker = fixtures.read(root/'collection/success.json')
        self.assertEqual(marker['provenance']['prior_collection_sha256'], 'older-reviewed-output')
        self.assertEqual(marker['provenance']['collection_sha256'], file_signature(root/'collection/collected.json'))
        after = fixtures.read(root/'evaluation/score.json')
        self.assertEqual(before['scores'], after['scores'])
        self.assertEqual([[s['dimensions'][0]['verdict'] for s in d['stages']] for d in before['deliveries']],
                         [[s['dimensions'][0]['verdict'] for s in d['stages']] for d in after['deliveries']])

    def test_manual_validation_report_is_bound_to_current_collection(self):
        fixture, root = self.fixture()
        marker = fixtures.read(root/'collection/success.json')
        marker.update(method='manual_validated', validation_report='old-validation.json', validation_sha256='old-hash')
        fixtures.write(root/'collection/success.json', marker)
        with patch.object(closure_apply, 'AUDIT', fixture.root/'audit'):
            result = closure_apply.one(root)
        self.assertEqual(result['status'], 'validated')
        marker = fixtures.read(root/'collection/success.json')
        validation = fixtures.read(root/marker['validation_report'])
        self.assertEqual(marker['prior_validation_report'], 'old-validation.json')
        self.assertEqual(validation['collected_sha256'], marker['sha256'])
        self.assertEqual(marker['validation_sha256'], file_signature(root/marker['validation_report']))


if __name__ == '__main__':
    unittest.main()
