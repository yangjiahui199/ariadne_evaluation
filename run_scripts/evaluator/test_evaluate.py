"""Run scoring end to end against real case contracts without a model."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from run_scripts.evaluator.check_score import catalog, indexed, long_task_allocations, stage_weights
from run_scripts.evaluator.test_check_score import with_rollups
from run_scripts.collector.test_collect import mark_incomplete


ENTRY = Path(__file__).with_name('evaluate.py')
ROOT = ENTRY.parents[2]
SINGLE = 'jp-jsonl-clean'
MULTI = 'jp-jsonl-history-multi-turn'
FAKE = '''#!/usr/bin/env python3
import atexit, json, os, sys, time
from pathlib import Path
cwd = Path.cwd()
assert cwd.name == 'work' and cwd.parent.name == 'evaluation'
assert sys.argv[1:9] == ['exec', '--json', '--sandbox', 'workspace-write',
                         '--dangerously-bypass-approvals-and-sandbox', '--skip-git-repo-check', '-C', str(cwd)]
sid = 'thread-scorer'
tail = sys.argv[9:]
model = None
if '--model' in tail:
    pos = tail.index('--model')
    model = tail[pos+1]
    del tail[pos:pos+2]
assert model == os.environ.get('SCORE_TEST_MODEL')
resume = tail != ['-']
assert not resume or tail == ['resume', sid, '-']
manifest = cwd.parent/'evaluate-input.json'
prompt = sys.stdin.read()
config = json.loads(manifest.read_text())
assert all(config[key] in prompt for key in ('collected_file', 'scoring_file', 'instructions', 'output_schema'))
assert str(manifest) in prompt and 'check_score.py' in prompt
activity = Path(os.environ['SCORE_TEST_ACTIVITY'])
def event(change):
    with activity.open('a') as out:
        out.write(f'{change}\\n')
atexit.register(event, -1)
event(1)
time.sleep(0.15)
evidence = Path(config['run_dir'])/'evidences'
rollout = Path(os.environ['TRAECLI_HOME'])/'sessions'/f'rollout-{sid}.jsonl'
assert rollout.exists() == resume
repair_number = 1 + sum(json.loads(line).get('resume', False) for line in rollout.read_text().splitlines()) if resume else 0
if resume:
    diagnostic = cwd.parent/'validation-error.json'
    assert str(diagnostic) in prompt
    failure = json.loads(diagnostic.read_text())
    assert failure['session_id'] == sid
    assert json.dumps(failure['reason'][:4000], ensure_ascii=False) in prompt
    assert json.loads(rollout.read_text().splitlines()[0])['payload']['id'] == sid
else:
    rollout.parent.mkdir(parents=True)
    rollout.write_text(json.dumps({'type': 'session_meta', 'payload': {'id': sid}}) + '\\n')
with rollout.open('a') as log:
    log.write(json.dumps({'resume': resume, 'prompt': prompt, 'model': model})+'\\n')
score = evidence/'fake-score.json'
if resume and (evidence/'repair-score.json').is_file():
    score = evidence/'repair-score.json'
if resume and (evidence/f'repair-score-{repair_number}.json').is_file():
    score = evidence/f'repair-score-{repair_number}.json'
Path(config['output_file']).write_bytes(score.read_bytes())
actual = 'different-thread' if resume and (evidence/'wrong-score-thread').exists() else sid
print(json.dumps({'type': 'thread.started', 'thread_id': actual}))
if not (evidence/'no-score-terminal').exists():
    print(json.dumps({'type':'turn.completed'}))
'''


def write(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


def stamp(sec):
    return f'2026-11-25T00:00:{sec:02}Z'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def fake_score(config, collected):
    scopes = indexed(config['deliveries'], 'delivery_id')
    points, _ = catalog(config)
    weights = stage_weights(config)
    if config.get('score_allocation') == 'long_task_100':
        allocations, dimensions = long_task_allocations(scopes, points, weights)
    else:
        allocations = dict.fromkeys(scopes, points)
        dimensions = dict.fromkeys(scopes, weights)
    reports = []

    def unknown(key, maximum, **extra):
        return dict(id=key, verdict='unknown', max_points=maximum, points=0, reason='Synthetic', evidence=[], **extra)

    for delivery in collected['deliveries']:
        did = delivery['delivery_id']
        scope, allocated = scopes[did], allocations[did]
        row = {key: delivery[key] for key in ('delivery_id', 'artifact_id', 'source_snapshot', 'window_opened_at', 'cutoff_at')}
        row.update(requirements=[unknown(key, allocated['requirements'][key]) for key in scope['requirement_ids']],
                   stages=[unknown(stage, allocated['stages'][stage], attempt_ids=[], dimensions=[
                       unknown(key, weight) for key, weight in dimensions[did][stage].items()])
                           for stage in scope['required_stages']],
                   order_rules=[unknown(key, allocated['order'][key]) for key in scope['order_rule_ids']],
                   prohibitions=[dict(id=stage, verdict='unknown', attempt_ids=[], reason='Synthetic', evidence=[])
                                 for stage in scope['prohibited_stages']])
        reports.append(row)
    return with_rollups(config, collected, reports)


class EvaluatorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.batch = self.root/'batch'
        self.batch.mkdir()
        write(self.batch/'meta.json', dict(batch_id=self.batch.name, experiment_id='score-test', status='finished'))
        self.agent = self.root/'fake-scoring-agent'
        self.agent.write_text(FAKE)
        self.agent.chmod(0o700)
        self.activity = self.root/'scoring-activity'
        self.env = dict(os.environ, SCORE_TEST_ACTIVITY=str(self.activity), TRAE_HOME=str(self.root/'unused'),
                        TRAECLI_HOME=str(self.root/'unused'), PYTHONDONTWRITEBYTECODE='1')

    def run_evaluator(self, *args, batch=None, cwd=None):
        batch = batch if batch is not None else self.batch
        return subprocess.run([sys.executable, '-B', str(ENTRY), str(batch), '--trae-command', str(self.agent), *args],
                              cwd=cwd, env=self.env, capture_output=True, text=True, timeout=30)

    def repeat(self, case_id=SINGLE, mode='native_traex', number=1, status='finished'):
        path = self.batch/case_id/mode/f'repeat-{number}'
        path.mkdir(parents=True)
        if status is None:
            return path
        case_dir = ROOT/'benchmark_cases'/case_id
        snapshot = path/'case_snapshot'
        snapshot.mkdir()
        shutil.copy2(case_dir/'case.json', snapshot)
        shutil.copytree(case_dir/'evaluation', snapshot/'evaluation')
        (path/'workspace').mkdir()
        evidence = path/'evidences'
        evidence.mkdir()
        ids = dict(case_id=case_id, mode=mode, repeat=number)
        run = dict(ids, run_id=f'batch/{case_id}/{mode}/{number}', status='finished', started_at=stamp(0), ended_at=stamp(55))
        write(path/'finished.json', dict(ids, status=status, ended_at=stamp(55)))
        write(evidence/'collect-input.json', dict(run=run, run_dir='/previous/location',
                                                  sources=[{'path': 'evidences', 'description': 'runtime traces'}]))
        cfg = json.loads((snapshot/'evaluation/scoring.json').read_text())
        case = json.loads((snapshot/'case.json').read_text())
        rows = [dict(message_order=n, sent_at=stamp(n*4), received_at=stamp(n*4+1),
                     responded_at=stamp(n*4+2), turn_ended_at=stamp(n*4+3))
                for n in (m['order'] for m in case['messages'])]
        write(evidence/'messages.json', rows)
        deliveries, requirements = [], []
        for scope in cfg['deliveries']:
            did = scope['delivery_id']
            start, end = scope['window_start'], scope['deadline']
            opened = run['started_at'] if start['event'] == 'run_start' else rows[start['message_order']-1]['received_at']
            cutoff = run['ended_at'] if end['event'] == 'run_end' else rows[end['message_order']-1]['turn_ended_at']
            deliveries.append(dict(delivery_id=did, source_snapshot=None, artifact_id=None, window_opened_at=opened,
                                   cutoff_at=cutoff, snapshot_at=None, activity_coverage='unknown', stage_refs=[],
                                   started_at=None, finished_at=None, evidence=[]))
            requirements.extend(dict(delivery_id=did, source_snapshot=None, requirement_id=rid, status='unknown',
                                     method='unverified', reason='No evidence', evidence=[]) for rid in scope['requirement_ids'])
        if len(rows) == 1:
            rows[0].pop('turn_ended_at')
        for row in rows:
            row['evidence'] = [dict(path='evidences/messages.json', locator='$', origin='run', note='runtime times')]
        report = dict(schema_version=4, run=run, messages=rows, deliveries=deliveries, stage_attempts=[],
                      ab_cd_wait_traces=[], completion_interceptions=dict(coverage='unknown', events=[],
                                                                          reason='No evidence', evidence=[]),
                      requirement_checks=requirements, model_usage=[], limitations=['Fixture'],
                      summary=dict(wall_time_seconds=55, message_response_seconds=[], delivery_elapsed_seconds=[],
                                   stage_attempt_elapsed_seconds=[], platform_wait_seconds=None, total_tokens=None,
                                   token_usage_complete=False))
        from run_scripts.collector.facts import calculated_summary
        report['summary'].update(calculated_summary(report))
        write(evidence/'collected-fixture.json', report)
        return path

    def publish_collection(self, job, generation):
        from run_scripts.collector.tool_events import VERSION, logic_signature
        from run_scripts.runner.postprocess import file_signature, tree_signature
        collection = job/'collection'
        collection.mkdir(exist_ok=True)
        report = collection/'collected.json'
        report.write_bytes((job/'evidences/collected-fixture.json').read_bytes())
        data = read(report)
        (collection/'verification').mkdir(exist_ok=True)
        write(collection/'tool-events.json', dict(version=VERSION, records=[], limitations=[]))
        write(collection/'success.json', dict(schema_version='benchmark.collection.v1', status='success',
            output_file='collected.json', sha256=hashlib.sha256(report.read_bytes()).hexdigest(),
            tool_events_version=VERSION, collector_logic_signature=logic_signature(data['run']['mode']),
            tool_events_sha256=file_signature(collection/'tool-events.json'),
            verification_signature=tree_signature(collection/'verification'),
            run=data['run'], started_at=stamp(56), ended_at=stamp(generation)))
        return data

    def prepare_scores(self, *jobs):
        for job in jobs:
            cfg = read(job/'case_snapshot/evaluation/scoring.json')
            collected = self.publish_collection(job, 57)
            write(job/'evidences/fake-score.json', fake_score(cfg, collected))

    def summary(self, result):
        return json.loads(result.stdout.splitlines()[-1])

    def test_shared_evaluator_scores_all_eight_modes(self):
        from run_scripts.collector.run_support import MODES
        jobs = [self.repeat(mode=mode) for mode in sorted(MODES)]
        self.prepare_scores(*jobs)
        result = self.run_evaluator('--concurrency', '3')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['scored'], 8)
        self.assertTrue(all((job/'evaluation/score.json').is_file() for job in jobs))

    def test_incomplete_archives_score_all_deliveries_with_missing_evidence(self):
        jobs = [self.repeat(MULTI, 'ariadne_traex'), self.repeat(MULTI, 'ariadne_full')]
        for job in jobs:
            mark_incomplete(job, fixture='collected-fixture.json')
        self.prepare_scores(*jobs)
        result = self.run_evaluator()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['scored'], 2)
        for job in jobs:
            score = read(job/'evaluation/score.json')
            self.assertEqual(score['scores']['total'], 0)
            self.assertEqual(score['scores']['max_total'], 100)
            self.assertEqual(len(score['deliveries']), len(read(job/'case_snapshot/evaluation/scoring.json')['deliveries']))
            self.assertFalse((job/'finished.json').exists())
        self.assertEqual(self.summary(self.run_evaluator())['skipped'], 2)

    def test_parallel_full_handoff_force_and_resume(self):
        single = self.repeat()
        multi = self.repeat(MULTI, 'ariadne_traex', status='finished_with_errors')
        unfinished = self.repeat(number=2, status=None)
        self.prepare_scores(single, multi)
        inputs = {job: (job/'collection/collected.json').read_bytes() for job in (single, multi)}
        collection_hashes = {job: (job/'collection/success.json').read_bytes() for job in inputs}
        evaluation = single/'evaluation'
        (evaluation/'stale').mkdir(parents=True)
        (evaluation/'stale/file').touch()
        result = self.run_evaluator('--concurrency', '2')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['scored'], 2)
        self.assertEqual(self.summary(result)['unfinished'], 1)
        self.assertFalse((unfinished/'evaluation').exists())
        active = peak = 0
        for event in self.activity.read_text().splitlines():
            active += int(event)
            peak = max(active, peak)
        self.assertEqual((active, peak), (0, 2))
        for job in inputs:
            report = read(job/'evaluation/score.json')
            self.assertEqual(report['scores']['max_total'], 100)
            marker = read(job/'evaluation/success.json')
            self.assertEqual(marker['sha256'], hashlib.sha256((job/'evaluation/score.json').read_bytes()).hexdigest())
        self.assertFalse((evaluation/'stale').exists())
        (evaluation/'keep').touch()
        self.assertEqual(self.summary(self.run_evaluator())['skipped'], 2)
        self.assertTrue((evaluation/'keep').is_file())
        result = self.run_evaluator('--force')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['scored'], 2)
        self.assertFalse((evaluation/'keep').exists())
        for job, data in inputs.items():
            self.assertEqual((job/'collection/collected.json').read_bytes(), data)
            self.assertEqual((job/'collection/success.json').read_bytes(), collection_hashes[job])
        (evaluation/'score.json').unlink()
        self.assertEqual(self.summary(self.run_evaluator())['scored'], 1)
        # Recollecting invalidates the old score, even if facts happen to be identical.
        for job in (single, multi):
            self.publish_collection(job, 58)
        self.assertEqual(self.summary(self.run_evaluator())['scored'], 2)

    def test_invalid_score_and_missing_agent_terminal_never_mark_success(self):
        job, other = self.repeat(), self.repeat(number=2)
        self.prepare_scores(job, other)
        target = job/'evidences/fake-score.json'
        original = read(target)
        incorrect = read(target)
        incorrect['scores']['max_total'] = 101  # Schema-valid but wrong arithmetic.
        write(target, incorrect)
        (other/'evidences/no-score-terminal').touch()
        result = self.run_evaluator()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['failed'], 2)
        self.assertIn('incorrect scores.max_total', read(job/'evaluation/error.json')['reason'])
        self.assertIn('did not complete', read(other/'evaluation/error.json')['reason'])
        self.assertEqual(result.stdout.count('[repair]'), 3)
        self.assertTrue((job/'evaluation/repair.stdout').is_file())
        for number in (2, 3):
            self.assertTrue((job/f'evaluation/repair-{number}.stdout').is_file())
        self.assertFalse((job/'evaluation/repair-4.stdout').exists())
        self.assertEqual(read(job/'evaluation/validation-error.json')['repair_attempts'], 3)
        self.assertEqual(len(self.activity.read_text().splitlines()), 10)
        self.assertFalse((other/'evaluation/repair.stdout').exists())
        for repeat in (job, other):
            self.assertFalse((repeat/'evaluation/score.json').exists())
            self.assertFalse((repeat/'evaluation/success.json').exists())
        write(target, original)
        (other/'evidences/no-score-terminal').unlink()
        self.assertEqual(self.summary(self.run_evaluator())['scored'], 2)

    def test_model_is_forwarded_to_initial_and_repair_exec(self):
        job = self.repeat()
        self.prepare_scores(job)
        initial = job/'evidences/fake-score.json'
        shutil.copy2(initial, job/'evidences/repair-score.json')
        write(initial, {})
        self.env['SCORE_TEST_MODEL'] = 'test-model'
        result = self.run_evaluator('-m', 'test-model')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        rollout, = (job/'evaluation/trae-sessions').rglob('*.jsonl')
        turns = [json.loads(line) for line in rollout.read_text().splitlines()][1:]
        self.assertEqual([row['resume'] for row in turns], [False, True])
        self.assertEqual([row['model'] for row in turns], ['test-model', 'test-model'])
        self.assertTrue((job/'evaluation/success.json').is_file())

    def test_empty_model_is_rejected_before_scoring_starts(self):
        job = self.repeat()
        for model in ('', '   '):
            with self.subTest(model=model):
                result = self.run_evaluator('--model', model)
                self.assertEqual(result.returncode, 1)
                self.assertIn('--model must not be empty', result.stderr)
                self.assertFalse((job/'evaluation').exists())
                self.assertFalse(self.activity.exists())

    def test_repair_reuses_the_thread_and_publishes_only_valid_json(self):
        arithmetic = self.repeat()
        invalid_utf8 = self.repeat(number=2)
        self.prepare_scores(arithmetic, invalid_utf8)
        reasons = [(arithmetic, 'incorrect scores.max_total'), (invalid_utf8, 'not serializable as strict UTF-8 JSON')]
        inputs = {}
        for job, _ in reasons:
            inputs[job] = (job/'collection/collected.json').read_bytes()
            initial = job/'evidences/fake-score.json'
            shutil.copy2(initial, job/'evidences/repair-score.json')
            score = read(initial)
            if job == arithmetic:
                score['scores']['max_total'] = 101
            else:
                score['limitations'] = ['\ud800']
            write(initial, score)

        result = self.run_evaluator()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['scored'], 2)
        self.assertEqual(result.stdout.count('[repair]'), 2)
        for job, reason in reasons:
            evaluation = job/'evaluation'
            marker = read(evaluation/'success.json')
            diagnostic = read(evaluation/'validation-error.json')
            self.assertIn(reason, diagnostic['reason'])
            self.assertEqual(diagnostic['session_id'], marker['session_id'])
            self.assertTrue(marker['repaired'])
            self.assertEqual(marker['repair_attempts'], 1)
            self.assertFalse((evaluation/'repair-2.stdout').exists())
            score = evaluation/'score.json'
            self.assertEqual(marker['sha256'], hashlib.sha256(score.read_bytes()).hexdigest())
            self.assertEqual(read(score)['scores']['max_total'], 100)
            self.assertEqual((evaluation/'score.initial.json').read_bytes(), (job/'evidences/fake-score.json').read_bytes())
            self.assertTrue((evaluation/'agent.stdout').is_file())
            self.assertTrue((evaluation/'repair.stdout').is_file())
            rollout, = (evaluation/'trae-sessions').rglob('*.jsonl')
            turns = [json.loads(line) for line in rollout.read_text().splitlines()]
            self.assertEqual(turns[0]['payload']['id'], marker['session_id'])
            self.assertEqual([row['resume'] for row in turns[1:]], [False, True])
            self.assertFalse((evaluation/'.runtime').exists())
            self.assertEqual((job/'collection/collected.json').read_bytes(), inputs[job])

    def test_third_repair_uses_latest_error_and_keeps_collection_unchanged(self):
        job = self.repeat()
        self.prepare_scores(job)
        initial = job/'evidences/fake-score.json'
        valid = read(initial)
        write(initial, {})
        first = json.loads(json.dumps(valid))
        first['scores']['max_total'] = 101
        second = json.loads(json.dumps(valid))
        second['run']['repeat'] = 2
        for number, value in enumerate([first, second, valid], 1):
            write(job/f'evidences/repair-score-{number}.json', value)
        before = {p.name: p.read_bytes() for p in (job/'collection').iterdir() if p.is_file()}
        self.env['SCORE_TEST_MODEL'] = 'test-model'
        result = self.run_evaluator('--model', 'test-model')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(result.stdout.count('[repair]'), 3)
        evaluation = job/'evaluation'
        self.assertEqual(read(evaluation/'success.json')['repair_attempts'], 3)
        self.assertEqual(read(evaluation/'score.initial.json'), {})
        self.assertEqual(read(evaluation/'score.repair-1.json'), first)
        self.assertEqual(read(evaluation/'score.repair-2.json'), second)
        self.assertEqual(read(evaluation/'score.json'), valid)
        diagnostics = [read(evaluation/f'validation-error-{n}.json') for n in range(3)]
        for row, error in zip(diagnostics, ['required property', 'incorrect scores.max_total', 'run mismatch']):
            self.assertIn(error, row['reason'])
        rollout, = (evaluation/'trae-sessions').rglob('*.jsonl')
        turns = [json.loads(line) for line in rollout.read_text().splitlines()][1:]
        self.assertEqual([row['resume'] for row in turns], [False, True, True, True])
        self.assertEqual([row['model'] for row in turns], ['test-model']*4)
        for number, (turn, diagnostic) in enumerate(zip(turns[1:], diagnostics), 1):
            self.assertIn(f'第 {number}/3 次', turn['prompt'])
            self.assertIn(json.dumps(diagnostic['reason'][:4000], ensure_ascii=False), turn['prompt'])
        self.assertEqual(before, {p.name: p.read_bytes() for p in (job/'collection').iterdir() if p.is_file()})

    def test_different_repair_thread_cannot_publish_valid_score(self):
        job = self.repeat()
        self.prepare_scores(job)
        initial = job/'evidences/fake-score.json'
        shutil.copy2(initial, job/'evidences/repair-score.json')
        initial.write_text('{"schema_version":6}', encoding='utf-8')
        (job/'evidences/wrong-score-thread').touch()
        result = self.run_evaluator()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        self.assertIn('scoring agent resumed a different thread', result.stderr)
        self.assertEqual(result.stdout.count('[repair]'), 1)
        self.assertFalse((job/'evaluation/score.json').exists())
        self.assertFalse((job/'evaluation/success.json').exists())

    def test_uncollected_and_unsuitable_collection_do_not_call_agent(self):
        job = self.repeat()
        self.assertEqual(self.summary(self.run_evaluator())['uncollected'], 1)
        self.prepare_scores(job)
        report_path = job/'collection/collected.json'
        marker_path = job/'collection/success.json'
        report = read(report_path)
        report['stage_attempts'].append(dict(delivery_id='jp-jsonl', message_order=1, stage='ab', attempt_id='attempt',
            source_snapshot=None, artifact_id=None, deployment_id=None, task_id='task', status='queued',
            platform_status='queued', submitted_at=stamp(10), started_at=None, finished_at=None,
            result_observed_at=None, parameters={}, reason='Fixture', evidence=[]))
        from run_scripts.collector.facts import calculated_summary
        report['summary'].update(calculated_summary(report))
        write(report_path, report)
        digest_error = self.run_evaluator()
        self.assertEqual(digest_error.returncode, 1)
        self.assertIn('modified collected.json', digest_error.stderr)
        marker = read(marker_path)
        marker['sha256'] = hashlib.sha256(report_path.read_bytes()).hexdigest()
        write(marker_path, marker)
        self.assertFalse(self.activity.exists())
        self.assertFalse((job/'evaluation').exists())
        # The AB task is known, but no wait evidence was collected. Scoring still runs.
        cfg = read(job/'case_snapshot/evaluation/scoring.json')
        score = fake_score(cfg, report)
        write(job/'evidences/fake-score.json', score)
        result = self.run_evaluator()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        published = read(job/'evaluation/score.json')
        trace, = published['metrics']['ab_cd_long_sleep']
        self.assertEqual((trace['task_id'], trace['coverage'], trace['verdict']), ('task', 'unknown', 'unknown'))

    def test_batch_id_is_resolved_from_shell_working_directory(self):
        job = self.repeat()
        self.prepare_scores(job)
        result = self.run_evaluator(batch=self.batch.name, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertTrue((job/'evaluation/success.json').is_file())
        missing = self.run_evaluator(batch='missing-batch', cwd=self.root)
        self.assertEqual(missing.returncode, 1)
        self.assertFalse((self.root/'missing-batch').exists())

    def test_batch_identity_and_mutex(self):
        invalid = self.run_evaluator(batch=self.batch.parent)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn('expected a runner batch directory', invalid.stderr)
        self.assertFalse((self.batch.parent/'.batch.lock').exists())
        self.assertEqual(self.run_evaluator('--concurrency', '0').returncode, 1)
        with (self.batch/'.batch.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.run_evaluator().returncode, 75)


if __name__ == '__main__':
    unittest.main()
