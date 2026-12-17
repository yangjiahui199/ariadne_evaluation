"""Test repeat collection against actual case contracts, using a local fake CLI."""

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


ENTRY = Path(__file__).with_name('collect.py')
ROOT = ENTRY.parents[2]
SINGLE = 'jp-jsonl-clean'
MULTI = 'jp-jsonl-history-multi-turn'

FAKE = '''#!/usr/bin/env python3
import atexit, json, os, sys, time
from pathlib import Path
cwd = Path.cwd()
assert sys.argv[1:9] == ['exec', '--json', '--sandbox', 'workspace-write',
                         '--dangerously-bypass-approvals-and-sandbox', '--skip-git-repo-check', '-C', str(cwd)]
assert cwd.name == 'verification'
sid = 'thread-collector'
tail = sys.argv[9:]
model = None
if '--model' in tail:
    pos = tail.index('--model')
    model = tail[pos+1]
    del tail[pos:pos+2]
assert model == os.environ.get('COLLECT_TEST_MODEL')
resume = tail != ['-']
assert not resume or tail == ['resume', sid, '-']
config_file = cwd.parent/'collect-input.json'
prompt = sys.stdin.read()
assert str(config_file) in prompt
config = json.loads(config_file.read_text())
assert config['verification_dir'] == str(cwd)
snapshot = Path(config['case_root'])
case = json.loads((snapshot/'case.json').read_text())
definition = snapshot/case['evaluation']['collection']
assert str(definition) in prompt
contract = json.loads(definition.read_text())
for key in ('instructions', 'criteria', 'output_schema'):
    assert str(snapshot/contract[key]) in prompt
activity = Path(os.environ['COLLECT_TEST_ACTIVITY'])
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
    reason = json.loads(diagnostic.read_text())['reason']
    assert json.dumps(reason[:4000], ensure_ascii=False) in prompt
    assert json.loads(rollout.read_text().splitlines()[0])['payload']['id'] == sid
else:
    rollout.parent.mkdir(parents=True)
    rollout.write_text(json.dumps({'type': 'session_meta', 'payload': {'id': sid}}) + '\\n')
with rollout.open('a') as stream:
    stream.write(json.dumps({'prompt': prompt, 'resume': resume, 'model': model})+'\\n')
report = evidence/'fake-response.json'
if resume and (evidence/'repair-response.json').is_file():
    report = evidence/'repair-response.json'
if resume and (evidence/f'repair-response-{repair_number}.json').is_file():
    report = evidence/f'repair-response-{repair_number}.json'
Path(config['output_file']).write_text(report.read_text())
(cwd/'probe.log').write_text('independent test log')
actual = 'different-thread' if resume and (evidence/'wrong-resume-id').exists() else sid
print(json.dumps({'type': 'thread.started', 'thread_id': actual}))
if not (evidence/'no-terminal').exists():
    print(json.dumps({'type':'turn.completed'}))
'''


def write(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


def stamp(sec):
    return f'2026-11-25T00:00:{sec:02}Z'


def mark_incomplete(path, *, delivered=1, terminal=0, fixture='fake-response.json'):
    """Keep a partial execution's original messages and missing checkpoints."""
    (path/'finished.json').unlink()
    manifest = json.loads((path/'evidences/collect-input.json').read_text())
    manifest['run']['status'] = 'failed'
    write(path/'evidences/collect-input.json', manifest)
    write(path/'result.json', dict(status='incomplete', errors=['execution stopped before all turns completed'],
                                  started_at=manifest['run']['started_at'], ended_at=manifest['run']['ended_at']))
    report = json.loads((path/'evidences'/fixture).read_text())
    report['run'] = manifest['run']
    rows = json.loads((path/'evidences/messages.json').read_text())
    for i, row in enumerate(rows):
        if i >= delivered:
            for key in ('sent_at', 'received_at', 'responded_at', 'turn_ended_at'):
                row[key] = None
        elif i >= terminal:
            row['responded_at'] = row['turn_ended_at'] = None
    write(path/'evidences/messages.json', rows)
    report['messages'] = [dict(row, evidence=[dict(path='evidences/messages.json', locator='$',
                                                 origin='run', note='original partial dispatch')]) for row in rows]
    if len(rows) == 1:
        report['messages'][0].pop('turn_ended_at', None)
    config = json.loads((path/'case_snapshot/evaluation/scoring.json').read_text())
    scopes = {d['delivery_id']: d for d in config['deliveries']}
    by_order = {r['message_order']: r for r in rows}
    for delivery in report['deliveries']:
        scope = scopes[delivery['delivery_id']]
        for field, anchor, event, time in [('window_opened_at', 'window_start', 'run_start', 'started_at'),
                                           ('cutoff_at', 'deadline', 'run_end', 'ended_at')]:
            point = scope[anchor]
            delivery[field] = (manifest['run'][time] if point['event'] == event else
                               by_order[point['message_order']]['received_at' if field == 'window_opened_at' else 'turn_ended_at'])
    from run_scripts.collector.facts import calculated_summary
    report['summary'].update(calculated_summary(report))
    write(path/'evidences'/fixture, report)
    return report


class CollectorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.batch = self.root/'batch'
        self.batch.mkdir()
        self.agent = self.root/'fake-traex'
        self.agent.write_text(FAKE)
        self.agent.chmod(0o700)
        self.activity = self.root/'activity'
        self.env = dict(os.environ, COLLECT_TEST_ACTIVITY=str(self.activity), TRAE_HOME=str(self.root/'unused'),
                        TRAECLI_HOME=str(self.root/'unused'), PYTHONDONTWRITEBYTECODE='1')

    def run_collector(self, *flags, batch=None, cwd=None):
        return subprocess.run([sys.executable, '-B', str(ENTRY), str(batch if batch is not None else self.batch),
                               '--trae-command', str(self.agent), *flags], cwd=cwd, env=self.env, text=True,
                              capture_output=True, timeout=30)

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
        write(evidence/'fake-response.json', report)
        return path

    def summary(self, result):
        return json.loads(result.stdout.splitlines()[-1])

    def test_shared_collector_discovers_and_collects_all_eight_modes(self):
        from run_scripts.collector.run_support import MODES
        jobs = [self.repeat(mode=mode) for mode in sorted(MODES)]
        result = self.run_collector('--concurrency', '3')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 8)
        self.assertTrue(all((job/'collection/success.json').is_file() for job in jobs))

    def test_raw_command_times_are_provided_and_omissions_are_repaired(self):
        from run_scripts.collector.test_tool_events import archive, command_rows
        job = self.repeat()
        raw = archive(job, command_rows())
        manifest = json.loads((job/'evidences/collect-input.json').read_text())
        manifest['sessions'] = [{'session_id': 'original', 'path': raw}]
        write(job/'evidences/collect-input.json', manifest)
        report = json.loads((job/'evidences/fake-response.json').read_text())
        did = report['deliveries'][0]['delivery_id']
        evidence = [dict(path=raw, locator='lines 2, 4; call_id=call_test', origin='run', note='original unit command')]
        attempt = dict(delivery_id=did, message_order=1, stage='ci.unit_test', attempt_id='local-call_test',
                       source_snapshot=None, artifact_id=None, deployment_id=None, task_id=None,
                       status='passed', platform_status=None, submitted_at=stamp(8), started_at=None,
                       finished_at=None, result_observed_at=stamp(11), parameters={}, reason='Actual unit test passed',
                       evidence=evidence)
        report['stage_attempts'] = [attempt]
        report['summary']['stage_attempt_elapsed_seconds'] = [dict(attempt_id=attempt['attempt_id'], seconds=None)]
        report['deliveries'][0]['stage_refs'] = [dict(attempt_id=attempt['attempt_id'], use='current',
                                                     reused_at=None, evidence=evidence)]
        write(job/'evidences/fake-response.json', report)
        repaired = json.loads(json.dumps(report))
        repaired['stage_attempts'][0].update(started_at=stamp(9), finished_at=stamp(10))
        repaired['summary']['stage_attempt_elapsed_seconds'] = [dict(attempt_id=attempt['attempt_id'], seconds=1)]
        write(job/'evidences/repair-response.json', repaired)
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(json.loads((job/'collection/collected.json').read_text()), repaired)
        marker = json.loads((job/'collection/success.json').read_text())
        self.assertEqual(marker['repair_attempts'], 1)
        self.assertIn('collector_logic_signature', marker)
        index = json.loads((job/'collection/tool-events.json').read_text())
        self.assertEqual(index['records'][0]['finished_at'], '2026-11-25T00:00:10.000Z')
        navigation = json.loads((job/'collection/collect-input.json').read_text())
        self.assertEqual(navigation['tool_events_version'], marker['tool_events_version'])
        self.assertEqual(self.summary(self.run_collector())['skipped'], 1)

    def test_old_logic_marker_recollects_only_affected_repeat(self):
        jobs = [self.repeat(number=1), self.repeat(number=2)]
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        marker = jobs[0]/'collection/success.json'
        data = json.loads(marker.read_text())
        data.pop('collector_logic_signature')
        write(marker, data)
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 1)
        self.assertEqual(self.summary(result)['skipped'], 1)

    def test_incomplete_archives_collect_without_filling_missing_turns(self):
        jobs = [self.repeat(MULTI, 'ariadne_traex'), self.repeat(MULTI, 'ariadne_full')]
        original = {job: mark_incomplete(job) for job in jobs}
        evidence = {job: (job/'evidences/messages.json').read_bytes() for job in jobs}
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 2)
        for job in jobs:
            collected = json.loads((job/'collection/collected.json').read_text())
            self.assertEqual(collected, original[job])
            self.assertEqual(collected['run']['status'], 'failed')
            self.assertEqual(collected['stage_attempts'], [])
            self.assertTrue(all(row['turn_ended_at'] is None for row in collected['messages']))
            self.assertTrue(all(row['sent_at'] is None for row in collected['messages'][1:]))
            self.assertEqual((job/'evidences/messages.json').read_bytes(), evidence[job])
            self.assertFalse((job/'finished.json').exists())
            navigation = json.loads((job/'collection/collect-input.json').read_text())
            self.assertIn('result.json', [row['path'] for row in navigation['sources']])
        self.assertEqual(self.summary(self.run_collector())['skipped'], 2)
        shutil.rmtree(jobs[0]/'collection')
        rerun = self.run_collector()
        self.assertEqual(self.summary(rerun)['collected'], 1)
        self.assertEqual(self.summary(rerun)['skipped'], 1)

    def test_incomplete_archive_waits_for_execution_cleanup(self):
        job = self.repeat(MULTI, 'ariadne_traex')
        mark_incomplete(job)
        write(job/'.child.json', {'pid': os.getpid()})
        result = self.run_collector()
        self.assertEqual(self.summary(result)['unfinished'], 1)
        self.assertFalse((job/'collection').exists())
        (job/'.child.json').unlink()
        self.assertEqual(self.summary(self.run_collector())['collected'], 1)

    def test_parallel_collect_skip_force_and_unfinished(self):
        single = self.repeat()
        multi = self.repeat(MULTI, 'ariadne_traex', status='finished_with_errors')
        third = self.repeat(SINGLE, 'traex_skill', 2)
        unfinished = self.repeat(SINGLE, number=2, status=None)
        collection = single/'collection'
        (collection/'stale-dir').mkdir(parents=True)
        (collection/'stale.txt').touch()
        result = self.run_collector('--concurrency', '2')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 3)
        self.assertEqual(self.summary(result)['unfinished'], 1)
        self.assertFalse((unfinished/'collection').exists())
        active = peak = 0
        for event in self.activity.read_text().splitlines():
            active += int(event)
            peak = max(active, peak)
        self.assertEqual((active, peak), (0, 2))
        self.assertFalse((collection/'stale-dir').exists())
        self.assertFalse((collection/'stale.txt').exists())
        for rep in (single, multi, third):
            c = rep/'collection'
            marker = json.loads((c/'success.json').read_text())
            self.assertEqual(marker['sha256'], hashlib.sha256((c/'collected.json').read_bytes()).hexdigest())
            self.assertTrue((c/'verification/probe.log').is_file())
            self.assertFalse((c/'.runtime').exists())
        (collection/'keep').touch()
        result = self.run_collector()
        self.assertEqual(self.summary(result)['skipped'], 3)
        self.assertTrue((collection/'keep').is_file())
        result = self.run_collector('--force', '--trae-command', str(self.root/'missing'))
        self.assertEqual(result.returncode, 1)
        self.assertTrue((collection/'keep').is_file())
        result = self.run_collector('--force')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 3)
        self.assertFalse((collection/'keep').exists())
        # A surviving marker without its output is not a completed collection.
        (collection/'collected.json').unlink()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 1)
        self.assertEqual(self.summary(result)['skipped'], 2)
        self.assertIn('rebuild collection directory', result.stdout)

    def test_validation_failure_exhausts_three_repairs_but_terminal_failure_does_not(self):
        no_terminal = self.repeat(number=2)
        (no_terminal/'evidences/no-terminal').touch()
        invalid = self.repeat()
        fixture = invalid/'evidences/fake-response.json'
        valid = fixture.read_text()
        # Even syntactically correct JSON and exit 0 do not suffice.
        fixture.write_text('{"schema_version":4}')
        result = self.run_collector()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['failed'], 2)
        self.assertIn('required property', (invalid/'collection/error.json').read_text())
        self.assertIn('did not complete', (no_terminal/'collection/error.json').read_text())
        self.assertEqual(result.stdout.count('[repair]'), 3)
        self.assertTrue((invalid/'collection/validation-error.json').is_file())
        self.assertTrue((invalid/'collection/repair.stdout').is_file())
        for number in (2, 3):
            self.assertTrue((invalid/f'collection/repair-{number}.stdout').is_file())
        self.assertFalse((invalid/'collection/repair-4.stdout').exists())
        self.assertEqual(json.loads((invalid/'collection/validation-error.json').read_text())['repair_attempts'], 3)
        self.assertEqual(len(self.activity.read_text().splitlines()), 10)  # Four invalid calls plus one nonterminal call.
        self.assertFalse((no_terminal/'collection/repair.stdout').exists())
        for rep in (invalid, no_terminal):
            self.assertFalse((rep/'collection/success.json').exists())
        report = json.loads(valid)
        report['messages'][0]['received_at'] = stamp(3)
        write(fixture, report)
        result = self.run_collector()
        self.assertEqual(result.returncode, 1)
        self.assertIn('wrong received_at', result.stderr)
        fixture.write_text(valid)
        (no_terminal/'evidences/no-terminal').unlink()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 2)
        self.assertFalse((invalid/'collection/error.json').exists())

    def test_model_is_forwarded_to_initial_and_repair_exec(self):
        rep = self.repeat()
        evidence = rep/'evidences'
        initial = evidence/'fake-response.json'
        shutil.copy2(initial, evidence/'repair-response.json')
        write(initial, {'schema_version': 4})
        self.env['COLLECT_TEST_MODEL'] = 'test-model'
        result = self.run_collector('--model', 'test-model')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        rollout, = (rep/'collection/trae-sessions').rglob('*.jsonl')
        turns = [json.loads(line) for line in rollout.read_text().splitlines()][1:]
        self.assertEqual([row['resume'] for row in turns], [False, True])
        self.assertEqual([row['model'] for row in turns], ['test-model', 'test-model'])
        self.assertTrue((rep/'collection/success.json').is_file())

    def test_empty_model_is_rejected_before_collection_starts(self):
        rep = self.repeat()
        for model in ('', '   '):
            with self.subTest(model=model):
                result = self.run_collector('--model', model)
                self.assertEqual(result.returncode, 1)
                self.assertIn('--model must not be empty', result.stderr)
                self.assertFalse((rep/'collection').exists())
                self.assertFalse(self.activity.exists())

    def test_repairs_candidate_in_same_thread_and_publishes(self):
        rep = self.repeat()
        evidence = rep/'evidences'
        collection = rep/'collection'
        initial = evidence/'fake-response.json'
        correct = evidence/'repair-response.json'
        shutil.copy2(initial, correct)
        report = json.loads(initial.read_text())
        report['messages'][0]['received_at'] = stamp(2)
        write(initial, report)

        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['collected'], 1)
        self.assertEqual(result.stdout.count('[repair]'), 1)
        marker = json.loads((collection/'success.json').read_text())
        diagnostic = json.loads((collection/'validation-error.json').read_text())
        self.assertEqual(marker['session_id'], diagnostic['session_id'])
        self.assertEqual(marker['sha256'], hashlib.sha256((collection/'collected.json').read_bytes()).hexdigest())
        self.assertTrue(marker['repaired'])
        self.assertEqual(marker['repair_attempts'], 1)
        self.assertFalse((collection/'repair-2.stdout').exists())
        self.assertIn('wrong received_at', diagnostic['reason'])
        self.assertEqual((collection/'candidate.initial.json').read_bytes(), initial.read_bytes())
        self.assertTrue((collection/'agent.stdout').is_file())
        self.assertTrue((collection/'repair.stdout').is_file())
        rollout, = (collection/'trae-sessions').rglob('*.jsonl')
        rows = [json.loads(line) for line in rollout.read_text().splitlines()]
        self.assertEqual(rows[0]['payload']['id'], marker['session_id'])
        self.assertEqual([row['resume'] for row in rows[1:]], [False, True])
        self.assertIn(diagnostic['reason'], rows[2]['prompt'])
        self.assertFalse((collection/'.runtime').exists())
        self.assertFalse((collection/'error.json').exists())

    def test_third_repair_uses_latest_error_and_preserves_each_candidate(self):
        rep = self.repeat()
        evidence = rep/'evidences'
        initial = evidence/'fake-response.json'
        valid = json.loads(initial.read_text())
        write(initial, {'schema_version': 4})
        first = json.loads(json.dumps(valid))
        first['messages'][0]['received_at'] = stamp(2)
        second = json.loads(json.dumps(valid))
        second['run']['repeat'] = 2
        for number, value in enumerate([first, second, valid], 1):
            write(evidence/f'repair-response-{number}.json', value)
        self.env['COLLECT_TEST_MODEL'] = 'test-model'
        result = self.run_collector('--model', 'test-model')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(result.stdout.count('[repair]'), 3)
        collection = rep/'collection'
        marker = json.loads((collection/'success.json').read_text())
        self.assertEqual(marker['repair_attempts'], 3)
        self.assertEqual(json.loads((collection/'candidate.initial.json').read_text()), {'schema_version': 4})
        self.assertEqual(json.loads((collection/'candidate.repair-1.json').read_text()), first)
        self.assertEqual(json.loads((collection/'candidate.repair-2.json').read_text()), second)
        self.assertEqual(json.loads((collection/'collected.json').read_text()), valid)
        diagnostics = [json.loads((collection/f'validation-error-{n}.json').read_text()) for n in range(3)]
        for row, error in zip(diagnostics, ['required property', 'wrong received_at', 'run.repeat']):
            self.assertIn(error, row['reason'])
        rollout, = (collection/'trae-sessions').rglob('*.jsonl')
        turns = [json.loads(line) for line in rollout.read_text().splitlines()][1:]
        self.assertEqual([row['resume'] for row in turns], [False, True, True, True])
        self.assertEqual([row['model'] for row in turns], ['test-model']*4)
        for number, (turn, diagnostic) in enumerate(zip(turns[1:], diagnostics), 1):
            self.assertIn(f'第 {number}/3 次', turn['prompt'])
            self.assertIn(json.dumps(diagnostic['reason'][:4000], ensure_ascii=False), turn['prompt'])

    def test_missing_wait_trace_does_not_prevent_collection(self):
        rep = self.repeat()
        source = rep/'evidences/fake-response.json'
        report = json.loads(source.read_text())
        report['stage_attempts'].append(dict(delivery_id='jp-jsonl', message_order=1, stage='ab', attempt_id='attempt',
            task_id='task', source_snapshot=None, artifact_id=None, deployment_id=None, status='queued', platform_status='queued',
            submitted_at=stamp(10), started_at=None, finished_at=None, result_observed_at=None, parameters={}, reason='Fixture', evidence=[]))
        from run_scripts.collector.facts import calculated_summary
        report['summary'].update(calculated_summary(report))
        write(source, report)
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertNotIn('[repair]', result.stdout)
        self.assertEqual(json.loads((rep/'collection/collected.json').read_text())['ab_cd_wait_traces'], [])

    def test_invalid_facts_and_unpublishable_json_trigger_repair(self):
        jobs = [(self.repeat(number=i), reason) for i, reason in enumerate((
            'duplicate event_id', 'Out of range float values', 'surrogates not allowed'), 1)]
        for rep, reason in jobs:
            source = rep/'evidences/fake-response.json'
            shutil.copy2(source, rep/'evidences/repair-response.json')
            report = json.loads(source.read_text())
            if reason == 'duplicate event_id':
                event = dict(event_id='same', occurred_at=stamp(10), delivery_id='jp-jsonl', reason='Fixture',
                             evidence=report['messages'][0]['evidence'])
                report['completion_interceptions']['events'] = [event, event]
                write(source, report)
            elif reason == 'Out of range float values':
                report['summary']['wall_time_seconds'] = 'OVERFLOW'
                source.write_text(json.dumps(report).replace('"OVERFLOW"', '1e999'), encoding='utf-8')
            else:
                report['limitations'] = ['\ud800']
                write(source, report)
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(result.stdout.count('[repair]'), len(jobs))
        for rep, reason in jobs:
            with self.subTest(reason=reason):
                self.assertIn(reason, json.loads((rep/'collection/validation-error.json').read_text())['reason'])
                self.assertTrue(json.loads((rep/'collection/success.json').read_text())['repaired'])

    def test_different_repair_thread_cannot_publish_a_valid_candidate(self):
        rep = self.repeat()
        evidence = rep/'evidences'
        initial = evidence/'fake-response.json'
        shutil.copy2(initial, evidence/'repair-response.json')
        initial.write_text('{"schema_version":4}', encoding='utf-8')
        (evidence/'wrong-resume-id').touch()

        result = self.run_collector()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        self.assertEqual(self.summary(result)['failed'], 1)
        self.assertIn('collector resumed a different thread', result.stderr)
        collection = rep/'collection'
        self.assertFalse((collection/'collected.json').exists())
        self.assertFalse((collection/'success.json').exists())
        self.assertTrue((collection/'validation-error.json').is_file())

    def test_batch_id_is_resolved_from_shell_working_directory(self):
        rep = self.repeat()
        result = self.run_collector(batch=self.batch.name, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertTrue((rep/'collection/success.json').is_file())
        missing = self.run_collector(batch='missing-batch', cwd=self.root)
        self.assertEqual(missing.returncode, 1)
        self.assertFalse((self.root/'missing-batch').exists())

    def test_batch_lock_and_cli_validation(self):
        self.assertEqual(self.run_collector(batch='relative').returncode, 1)
        self.assertEqual(self.run_collector('--concurrency', '0').returncode, 1)
        with (self.batch/'.batch.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.run_collector().returncode, 75)

    def test_force_refuses_to_follow_symlink(self):
        rep = self.repeat()
        outside = self.root/'outside'
        outside.mkdir()
        (outside/'keep').touch()
        (rep/'collection').symlink_to(outside, target_is_directory=True)
        result = self.run_collector('--force')
        self.assertEqual(result.returncode, 1)
        self.assertTrue((outside/'keep').is_file())
        self.assertTrue((rep/'collection').is_symlink())


if __name__ == '__main__':
    unittest.main()
