"""Exercise direct CLI invocation with local Ariadne command substitutes."""

import ast
import asyncio
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from run_scripts.ablation import run
from run_scripts.ablation.adapters import Ariadne


FAKE_CLI = r'''
import json, os, subprocess, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path
argv = sys.argv[1:]
assert argv[0] in {'start', 'submit'}
command = argv[0]
options = argv[:argv.index('--')] if '--' in argv else argv
assert '--router' not in options
assert not any(flag in options for flag in ['--mode', '--objective-runtime', '--context-exposure', '--evidence-root'])
fault = os.environ.get('ABLATION_TEST_FAULT')
if fault == 'unsupported-flags' and any(flag in options for flag in ['--no-objective-runtime', '--summary-only-context']):
    print('unsupported startup flag', file=sys.stderr)
    sys.exit(64)
def option(key):
    return options[options.index(key)+1]
project = Path(option('--project-root'))
assert project == Path.cwd()
home = Path(os.environ['TRAECLI_HOME'])
with (Path.cwd()/'home-seen.jsonl').open('a') as stream:
    stream.write(json.dumps({'runtime_home':str(home), 'user_id':json.loads((home/'auth.json').read_text())['trae']['user_id']})+'\n')
sid = option('--session-id') if '--session-id' in options else 'session-fake'
session = Path(option('--ariadne-home'))/'sessions'/sid
session.mkdir(parents=True, exist_ok=True)
(session/'session.json').write_text(json.dumps({'session_id': sid}))
(session/'events.jsonl').touch(exist_ok=True)
if command == 'start':
    print(json.dumps({'command': 'start', 'session_id': sid, 'status': 'idle'}))
    sys.exit(0)
if fault == 'hang-with-detached-child':
    ready = project/'detached.pid'
    script = 'import os, sys, time; from pathlib import Path; Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)'
    subprocess.Popen([sys.executable, '-c', script, str(ready)], start_new_session=True)
    time.sleep(60)
if fault == 'no-json':
    print('fake submit failure', file=sys.stderr)
    sys.exit(70)
text, = argv[argv.index('--')+1:]
turns = session/'turns.jsonl'
number = len(turns.read_text().splitlines())+1 if turns.exists() else 1
with turns.open('a') as stream:
    stream.write(json.dumps({'text': text, 'seq': number, 'turn_id': f'turn-{number}'})+'\n')
if fault == 'short-lived-descendant' and number == 7:
    subprocess.Popen([sys.executable, '-c',
                      'import time; time.sleep(1)'], start_new_session=True)
if fault in {'forced-cleanup', 'forced-cleanup-failed'} and number == 7:
    ready = project/'residual.pid'
    subprocess.Popen([sys.executable, '-c',
                      'import os,sys,time; from pathlib import Path; Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(180)',
                      str(ready)], start_new_session=True)
    while not ready.exists():
        time.sleep(0.01)
agent_id = 'thread-'+uuid.uuid4().hex
agent_rollout = home/'sessions'/('rollout-'+agent_id+'.jsonl')
agent_rollout.parent.mkdir(parents=True,exist_ok=True)
agent_rollout.write_text(json.dumps({'type':'session_meta','payload':{'id':agent_id,'cwd':str(Path.cwd())}})+'\n')
agent_trace = session/'attempts'/str(number); agent_trace.mkdir(parents=True)
(agent_trace/'stdout.jsonl').write_text(json.dumps({'type':'thread.started','thread_id':agent_id})+'\n')
(project/'last-message.txt').write_text(text)
actual = 'different' if fault == 'ariadne-id' and number == 2 else sid
status = 'waiting' if (fault == 'waiting' or (fault == 'waiting-middle' and number in {1, 2, 5})
    or (fault == 'waiting-last' and number == 9)) else 'failed' if (
    fault == 'failed' or (fault == 'failed-middle' and number == 3)
    or (fault == 'forced-cleanup-failed' and number == 7)) else 'success'
reply_at = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
turn = {'session_id': actual, 'turn_id': f'turn-{number}'}
outputs = []
if status == 'waiting':
    outputs.append({'session_id':actual, 'turn_id':turn['turn_id'], 'kind':'ask',
                    'message':'waiting for the next instruction', 'created_at':reply_at})
else:
    turn['terminal_output'] = {'message':'done'}
print(json.dumps({'command': 'submit', 'result': {'session_id': actual, 'status': status,
    'latest_session_status': status, 'turn': turn, 'outputs': outputs}}))
if fault == 'terminal-json-exit-70':
    print('fake cleanup failure after terminal response', file=sys.stderr)
    sys.exit(70)
sys.exit(1 if status == 'failed' else 0)
'''


def namespace_host_process(repeat, name, namespace_pid):
    profile = json.loads((repeat/'evidences/commands'/f'{name}.pid-isolation.json').read_text())
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            if os.readlink(entry/'ns/pid') != profile['pid_namespace']:
                continue
            status = (entry/'status').read_text()
            local = next(line for line in status.splitlines() if line.startswith('NSpid:')).split()[-1]
            if int(local) == namespace_pid:
                start = (entry/'stat').read_text().rsplit(')', 1)[1].split()[19]
                return {'pid':int(entry.name), 'pid_start':start}
        except (OSError, StopIteration):
            continue
    raise AssertionError(f'namespace process {namespace_pid} is missing')


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cli = self.root/'ariadne-cli.py'
        self.cli.write_text(FAKE_CLI)
        self.exp = self.root/'experiment'
        self.exp.mkdir()
        self.batches = self.root/'batches'
        self.env = dict(os.environ, TRAE_HOME=str(self.root/'no-shared-config'), TRAECLI_HOME=str(self.root/'no-auth'))
        self.auth_home = self.root/'no-auth'
        self.auth_home.mkdir()
        (self.auth_home/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':'test-user'}}))
        self.config = dict(experiment_id='test', description='local Ariadne ablations', repeat=1, trae_homes=[dict(id='test', home=str(self.auth_home), concurrency=3)],
            case_ids=['jp-jsonl-clean', 'jp-jsonl-history-multi-turn'],
            modes=[dict(id=mode, command=[sys.executable, str(self.cli)]) for mode in run.MODE_SETTINGS])
        self.save()

    def save(self):
        (self.exp/'experiment.json').write_text(json.dumps(self.config))

    def select(self, mode='ariadne_full', case='jp-jsonl-clean'):
        self.config['modes'] = [next(m for m in self.config['modes'] if m['id'] == mode)]
        self.config['case_ids'] = [case]
        self.save()

    def argv(self, batch='demo'):
        return [sys.executable, '-B', str(Path(run.__file__)), str(self.exp), batch, '--batch-root', str(self.batches)]

    def test_every_mode_uses_selected_pool_home_for_all_turns(self):
        second = self.root/'second-home'; second.mkdir()
        (second/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':'second-user'}}))
        self.config['trae_homes'] = [dict(id='first', home=str(self.auth_home), concurrency=1),
                                     dict(id='second', home=str(second), concurrency=1)]
        (self.exp/'experiment.json').write_text(json.dumps(self.config))
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        accounts = set()
        for case in self.config['case_ids']:
            for mode in self.config['modes']:
                repeat = self.batches/'demo'/case/mode['id']/'repeat-1'
                rows = [json.loads(line) for line in (repeat/'workspace/home-seen.jsonl').read_text().splitlines()]
                selected = json.loads((repeat/'evidences/run-home.json').read_text())
                expected = 'test-user' if selected['source_home'] == str(self.auth_home) else 'second-user'
                self.assertEqual({row['user_id'] for row in rows}, {expected})
                self.assertEqual({row['runtime_home'] for row in rows}, {selected['trae_cli_home']})
                self.assertEqual(selected['source_home'], selected['trae_cli_home'])
                self.assertFalse((repeat/'.runtime/trae-cli').exists())
                self.assertTrue((Path(selected['source_home'])/'auth.json').is_file())
                index = json.loads((repeat/'evidences/trae/session-index.json').read_text())
                self.assertTrue(index['sessions'])
                self.assertEqual(index['missing_session_ids'],[])
                for row in index['sessions']:
                    rollout = repeat/'evidences'/row['path']
                    header = json.loads(rollout.read_text().splitlines()[0])['payload']
                    self.assertEqual(header['cwd'],str(repeat/'workspace'))
                    self.assertEqual(header['id'],row['session_id'])
                accounts.add(expected)
        self.assertEqual(accounts, {'test-user','second-user'})

    def invoke(self, *extra, batch='demo'):
        return subprocess.run([*self.argv(batch), *extra], env=self.env, capture_output=True, text=True, timeout=60)

    def test_all_modes_multiline_sessions_snapshots_and_resume(self):
        first = self.invoke()
        self.assertEqual(first.returncode, 0, first.stdout+first.stderr)
        batch = self.batches/'demo'
        self.assertEqual(json.loads((batch/'meta.json').read_text())['successful'], 8)
        for case in self.config['case_ids']:
            definition = json.loads((run.ROOT/'benchmark_cases'/case/'case.json').read_text())
            texts = [run.message_input(run.ROOT/'benchmark_cases'/case, m)[0] for m in definition['messages']]
            for mode, settings in run.MODE_SETTINGS.items():
                repeat = batch/case/mode/'repeat-1'
                evidence = repeat/'evidences'
                installed = json.loads((evidence/'ablation.json').read_text())
                for key, value in settings.items():
                    self.assertEqual(installed[key], value)
                if settings['workflow_installed']:
                    self.assertEqual(run.digest_path(repeat/'workspace/.ariadne'),
                                     run.digest_path(run.DEPENDS/run.WORKFLOW_DEPENDENCY))
                    self.assertEqual(installed['workflow_space'], run.WORKFLOW_SPACE)
                    self.assertEqual(installed['dependency_source'], str(run.DEPENDS/run.WORKFLOW_DEPENDENCY))
                    for kind in ('routers', 'nodes'):
                        self.assertEqual({p.name for p in (repeat/'workspace/.ariadne'/kind).iterdir()},
                                         {run.WORKFLOW_SPACE})
                else:
                    self.assertFalse((repeat/'workspace/.ariadne').exists())
                    self.assertTrue((repeat/'workspace/.trae/skills/dev-sim/SKILL.md').is_file())
                    self.assertFalse((repeat/'workspace/.claude/skills').exists())
                starts = [json.loads(line) for line in (evidence/'cli-invocations.jsonl').read_text().splitlines()]
                self.assertEqual(len(starts), len(texts)+1)
                self.assertEqual({row['session_id'] for row in starts}, {'session-fake'})
                for row in starts:
                    self.assertEqual(row['requested_objective_runtime_enabled'], settings['objective_runtime_enabled'])
                    self.assertEqual(row['requested_context_exposure'], settings['context_exposure'])
                turns = evidence/'ariadne/sessions/session-fake/turns.jsonl'
                self.assertEqual([json.loads(line)['text'] for line in turns.read_text().splitlines()], texts)
                navigation = json.loads((evidence/'collect-input.json').read_text())
                for snapshot in navigation['delivery_snapshots']:
                    self.assertTrue((repeat/snapshot['path']/'last-message.txt').is_file())
        before = run.digest_path(batch/'jp-jsonl-clean/ariadne_full/repeat-1')
        resumed = self.invoke()
        self.assertEqual(resumed.returncode, 0, resumed.stdout+resumed.stderr)
        self.assertEqual(resumed.stdout.count('[skip]'), 8)
        self.assertEqual(run.digest_path(batch/'jp-jsonl-clean/ariadne_full/repeat-1'), before)

    def test_dry_run_default_location_and_fixed_mode_validation(self):
        preview = self.invoke('--dry-run')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(json.loads(preview.stdout)['planned'], 8)
        self.assertFalse(self.batches.exists())
        self.select()
        cwd = self.root/'shell-directory'; cwd.mkdir()
        result = subprocess.run(self.argv()[:-2], cwd=cwd, env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertTrue((cwd/'demo/jp-jsonl-clean/ariadne_full/repeat-1/finished.json').is_file())
        self.config['modes'] = [{'id': 'native_traex'}]; self.save()
        self.assertEqual(self.invoke('--dry-run').returncode, 1)
        self.config['modes'] = [{'id': 'ariadne_full', 'trae_args': []}]; self.save()
        self.assertEqual(self.invoke('--dry-run').returncode, 1)
        self.config['modes'] = [{'id': 'ariadne_full', 'timeout_seconds': 1}]; self.save()
        self.assertEqual(self.invoke('--dry-run').returncode, 1)
        self.config['modes'] = [{'id': 'ariadne_full', 'command': ['ariadne', '--no-objective-runtime']}]; self.save()
        self.assertEqual(self.invoke('--dry-run').returncode, 1)

    def test_direct_cli_flags_are_repeated_without_intercepting_user_messages(self):
        for mode, settings in run.MODE_SETTINGS.items():
            adapter = Ariadne({'id': mode}, self.root/'workspace', self.root/'evidences', self.root/'.runtime', None)
            for command in ['start', 'submit']:
                argv = adapter.args(command)
                self.assertEqual(argv[:2], ['ariadne', command])
                self.assertEqual('--no-objective-runtime' in argv, not settings['objective_runtime_enabled'])
                self.assertEqual('--summary-only-context' in argv, settings['context_exposure'] == 'summary_only')
        self.assertFalse(Path(run.__file__).with_name('ariadne_cli.mjs').exists())

    def test_adapter_extracts_current_turn_reply_from_outputs_for_every_status(self):
        workspace = self.root/'output-workspace'; workspace.mkdir()
        evidence = self.root/'output-evidence'; evidence.mkdir()
        runtime = self.root/'output-runtime'; runtime.mkdir()
        output = evidence/'response.stdout'
        for status, kind in [('success','final'), ('failed','error'), ('canceled','error'), ('waiting','ask')]:
            with self.subTest(status=status):
                expected = {}
                async def call(argv, name):
                    expected['at'] = run.utc()
                    output.write_text(json.dumps({'command':'submit','result':{
                        'session_id':'session-output','status':status,'latest_session_status':status,
                        'turn':{'session_id':'session-output','turn_id':'turn-output'},
                        'outputs':[
                            {'session_id':'session-output','turn_id':'turn-output','kind':kind,
                             'message':status+' reply','created_at':expected['at']},
                            {'session_id':'session-output','turn_id':'turn-output','kind':'progress','message':'progress'},
                            {'session_id':'foreign','turn_id':'turn-output','kind':'final','message':'foreign reply'},
                            {'session_id':'session-output','turn_id':'old-turn','kind':'final','message':'old reply'}]}}))
                    return (1 if status == 'failed' else 0), output
                adapter = Ariadne({'id':'ariadne_full'}, workspace, evidence, runtime, call)
                adapter.session = 'session-output'
                record = asyncio.run(adapter.send(1, 'task', allow_waiting=True))
                self.assertEqual(record['response'], status+' reply')
                self.assertEqual(record['responded_at'], expected['at'])
                self.assertEqual(record['status'], status)
                self.assertEqual(record['turn_ended_at'] is None, status == 'waiting')


    def prepare_postprocessing_fixture(self, repeat):
        from run_scripts.collector import test_collect
        from run_scripts.evaluator import test_evaluate
        from run_scripts.collector.facts import calculated_summary
        evidence = repeat/'evidences'
        observed = json.loads((evidence/'messages.json').read_text())
        navigation = json.loads((evidence/'collect-input.json').read_text())
        template = test_collect.CollectorTest()
        template.setUp()
        self.addCleanup(template.doCleanups)
        template_repeat = template.repeat(case_id=navigation['run']['case_id'], mode=navigation['run']['mode'])
        report = json.loads((template_repeat/'evidences/fake-response.json').read_text())
        report['run'] = navigation['run']
        report['messages'] = [{key: row[key] for key in ('message_order', 'sent_at', 'received_at',
                                                     'responded_at', 'turn_ended_at')} for row in observed]
        for message in report['messages']:
            message['evidence'] = [dict(path='evidences/messages.json', locator=f'$[{message["message_order"]-1}]',
                                        origin='run', note='Actual runtime message')]
        scoring = json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())
        fields = {'message_received': 'received_at', 'message_sent': 'sent_at',
                  'message_responded': 'responded_at', 'message_turn_ended': 'turn_ended_at'}

        def resolve(anchor):
            if anchor['event'] in {'run_start', 'run_end'}:
                return report['run']['started_at' if anchor['event'] == 'run_start' else 'ended_at']
            return report['messages'][anchor['message_order']-1][fields[anchor['event']]]

        scopes = {row['delivery_id']: row for row in scoring['deliveries']}
        for delivery in report['deliveries']:
            scope = scopes[delivery['delivery_id']]
            delivery['window_opened_at'] = resolve(scope['window_start'])
            delivery['cutoff_at'] = resolve(scope['deadline'])
            delivery['evidence'].append(dict(path='collection/verification/ariadne-execution.json',
                                            locator='$', origin='collector', note='Fixture outer execution; coverage incomplete'))
        if len(observed) == 1:
            for message in report['messages']:
                message.pop('turn_ended_at')
        report['summary'].update(calculated_summary(report))
        (evidence/'fake-response.json').write_text(json.dumps(report))
        collector = self.root/'fake-collector'
        collector.write_text(test_collect.FAKE); collector.chmod(0o700)
        scorer = self.root/'fake-scorer'
        scorer.write_text(test_evaluate.FAKE); scorer.chmod(0o700)
        env = dict(self.env, COLLECT_TEST_ACTIVITY=str(self.root/'collect-activity'),
                   SCORE_TEST_ACTIVITY=str(self.root/'score-activity'))
        (evidence/'fake-score.json').write_text(json.dumps(test_evaluate.fake_score(scoring, report)))
        return collector, scorer, env

    def test_terminal_response_with_exit_error_remains_collectable_and_scoreable(self):
        self.select()
        self.env['ABLATION_TEST_FAULT'] = 'terminal-json-exit-70'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        batch = self.batches/'demo'
        repeat = batch/'jp-jsonl-clean/ariadne_full/repeat-1'
        evidence = repeat/'evidences'
        self.assertEqual(json.loads((repeat/'finished.json').read_text())['status'], 'finished_with_errors')
        observed = json.loads((evidence/'messages.json').read_text())
        self.assertEqual(observed[0]['status'], 'failed')
        self.assertEqual(observed[0]['exit_code'], 70)
        invocations = [json.loads(line) for line in (evidence/'cli-invocations.jsonl').read_text().splitlines()]
        self.assertTrue(invocations[-1]['accepted'])
        self.assertTrue(invocations[-1]['response_verified'])
        self.assertFalse(invocations[-1]['expected_exit'])
        self.assertEqual(invocations[-1]['exit_code'], 70)
        collector, scorer, env = self.prepare_postprocessing_fixture(repeat)
        collected = subprocess.run([sys.executable, '-B', str(run.ROOT/'run_scripts/collector/collect.py'),
                                   str(batch), '--trae-command', str(collector), '--concurrency', '1'],
                                  env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(collected.returncode, 0, collected.stdout+collected.stderr)
        self.assertTrue((repeat/'collection/success.json').is_file())
        outer = json.loads((repeat/'collection/verification/ariadne-execution.json').read_text())
        self.assertEqual(outer['root_coverage'], 'partial')
        self.assertFalse(outer['business_actions_complete'])
        scored = subprocess.run([sys.executable, '-B', str(run.ROOT/'run_scripts/evaluator/evaluate.py'),
                                str(batch), '--trae-command', str(scorer), '--concurrency', '1'],
                               env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(scored.returncode, 0, scored.stdout+scored.stderr)
        self.assertTrue((repeat/'evaluation/score.json').is_file())
        self.assertEqual(json.loads((repeat/'finished.json').read_text())['status'], 'finished_with_errors')

    def test_strict_multi_turn_waiting_is_collectable_and_scoreable_without_fake_end_times(self):
        self.select(case='semver-index-protocol-multi')
        self.env['ABLATION_TEST_FAULT'] = 'waiting-middle'
        executed = self.invoke()
        self.assertEqual(executed.returncode, 0, executed.stdout+executed.stderr)
        batch = self.batches/'demo'
        repeat = batch/'semver-index-protocol-multi/ariadne_full/repeat-1'
        config = json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())
        self.assertTrue(config['require_proven_dispatch'])
        collector, scorer, env = self.prepare_postprocessing_fixture(repeat)
        collected = subprocess.run([sys.executable,'-B',str(run.ROOT/'run_scripts/collector/collect.py'),
                                    str(batch),'--trae-command',str(collector),'--concurrency','1'],
                                   env=env,capture_output=True,text=True,timeout=30)
        self.assertEqual(collected.returncode, 0, collected.stdout+collected.stderr)
        report = json.loads((repeat/'collection/collected.json').read_text())
        self.assertIsNone(report['messages'][0]['turn_ended_at'])
        self.assertIsNone(report['messages'][1]['turn_ended_at'])
        primary = next(d for d in report['deliveries'] if d['delivery_id']=='primary-contract')
        self.assertIsNone(primary['cutoff_at'])
        trace = json.loads((repeat/'collection/verification/ariadne-execution.json').read_text())
        self.assertEqual(set(trace['waiting_dispatch_boundaries']), {'1','2','5'})
        scored = subprocess.run([sys.executable,'-B',str(run.ROOT/'run_scripts/evaluator/evaluate.py'),
                                 str(batch),'--trae-command',str(scorer),'--concurrency','1'],
                                env=env,capture_output=True,text=True,timeout=30)
        self.assertEqual(scored.returncode, 0, scored.stdout+scored.stderr)
        score = json.loads((repeat/'evaluation/score.json').read_text())
        self.assertIsNone(score['deliveries'][0]['cutoff_at'])
        # A strict case still rejects waiting dispatch without verified evidence.
        from run_scripts.evaluator.check_score import verify_score
        with self.assertRaisesRegex(ValueError, 'previous turn ending is not proven'):
            verify_score(config, report, score)
        # The trace must remain reproducible from the original response.
        from run_scripts.collector.ariadne_execution import load_execution
        from run_scripts.runner.run import RunError
        output = repeat/'evidences/commands/turn-01.stdout'
        raw = output.read_text()
        changed = json.loads(raw)
        changed['result']['status'] = 'success'
        output.write_text(json.dumps(changed))
        with self.assertRaisesRegex(RunError, 'does not prove'):
            load_execution(report, repeat, verify_raw=True)
        output.write_text(raw)
        # Changing the checkpoint into a fictional Runtime turn end is invalid.
        report['messages'][0]['turn_ended_at'] = trace['waiting_dispatch_boundaries']['1']
        with self.assertRaisesRegex(ValueError, 'cannot be rewritten'):
            verify_score(config, report, score, external=trace)

    def test_incomplete_rebuilds_from_first_message_and_new_repeats_are_added(self):
        self.select(case='jp-jsonl-history-multi-turn')
        self.env['ABLATION_TEST_FAULT'] = 'waiting'
        stopped = self.invoke()
        self.assertEqual(stopped.returncode, 1)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_full/repeat-1'
        self.assertFalse((repeat/'finished.json').exists())
        messages = json.loads((repeat/'evidences/messages.json').read_text())
        self.assertEqual(len(messages), 9)
        self.assertTrue(all(row['sent_at'] for row in messages))
        self.assertTrue(all(row['status'] == 'waiting' and row['turn_ended_at'] is None for row in messages))
        del self.env['ABLATION_TEST_FAULT']
        self.config['repeat'] = 2; self.save()
        resumed = self.invoke()
        self.assertEqual(resumed.returncode, 0, resumed.stdout+resumed.stderr)
        self.assertIn('rebuild incomplete repeat', resumed.stdout)
        self.assertTrue(repeat.with_name('repeat-2').joinpath('finished.json').exists())
        turns = repeat/'evidences/ariadne/sessions/session-fake/turns.jsonl'
        self.assertEqual(len(turns.read_text().splitlines()), 9)

    def test_multi_turn_waiting_continues_all_modes_without_fabricating_turn_end(self):
        self.config['case_ids'] = ['jp-jsonl-history-multi-turn']; self.save()
        self.env['ABLATION_TEST_FAULT'] = 'waiting-middle'
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        for mode in run.MODE_SETTINGS:
            repeat = self.batches/'demo/jp-jsonl-history-multi-turn'/mode/'repeat-1'
            evidence = repeat/'evidences'
            messages = json.loads((evidence/'messages.json').read_text())
            self.assertEqual(len(messages), 9)
            self.assertTrue(all(row['sent_at'] for row in messages))
            self.assertEqual({row['session_id'] for row in messages}, {'session-fake'})
            for number in [1, 2, 5]:
                waiting = messages[number-1]
                self.assertEqual(waiting['status'], 'waiting')
                self.assertIsNone(waiting['turn_ended_at'])
                self.assertTrue(waiting['cli_returned_at'])
                self.assertTrue(waiting['responded_at'])
                self.assertTrue(messages[number]['continued_after_waiting'])
                self.assertGreaterEqual(messages[number]['sent_at'], waiting['cli_returned_at'])
            self.assertEqual(json.loads((repeat/'result.json').read_text())['status'], 'finished')
            self.assertTrue((repeat/'finished.json').exists())
            self.assertTrue(json.loads((evidence/'ablation.json').read_text())['allow_waiting_for_multi_turn'])
            config = json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())
            waiting_deliveries = {d['delivery_id'] for d in config['deliveries'] if max(d['message_orders']) == 2}
            self.assertTrue(waiting_deliveries)
            case = json.loads((repeat/'case_snapshot/case.json').read_text())
            message = case['messages'][1]
            expected_text = ((repeat/'case_snapshot'/message['path']).read_text()
                             if message['type'] == 'file' else message['task'])
            snapshots = json.loads((evidence/'collect-input.json').read_text())['delivery_snapshots']
            for snapshot in snapshots:
                if snapshot['delivery_id'] in waiting_deliveries:
                    self.assertEqual(snapshot['boundary_event'], 'cli_returned_waiting')
                    self.assertEqual(snapshot['snapshot_at'], messages[1]['cli_returned_at'])
                    self.assertEqual((repeat/snapshot['path']/'last-message.txt').read_text(), expected_text)

    def test_single_turn_waiting_still_stops_without_a_completion_marker(self):
        self.select()
        self.env['ABLATION_TEST_FAULT'] = 'waiting'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-clean/ariadne_full/repeat-1'
        self.assertEqual(json.loads((repeat/'result.json').read_text())['status'], 'incomplete')
        self.assertFalse((repeat/'finished.json').exists())
        self.assertIn('no terminal turn', result.stdout)

    def test_multi_turn_failed_message_continues_and_keeps_the_error(self):
        self.config['case_ids'] = ['jp-jsonl-history-multi-turn']; self.save()
        self.env['ABLATION_TEST_FAULT'] = 'failed-middle'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        for mode in run.MODE_SETTINGS:
            repeat = self.batches/'demo/jp-jsonl-history-multi-turn'/mode/'repeat-1'
            messages = json.loads((repeat/'evidences/messages.json').read_text())
            self.assertTrue(all(row['sent_at'] for row in messages))
            self.assertEqual(messages[2]['status'], 'failed')
            self.assertTrue(messages[2]['turn_ended_at'])
            self.assertGreaterEqual(messages[3]['sent_at'], messages[2]['turn_ended_at'])
            record = json.loads((repeat/'result.json').read_text())
            self.assertEqual(record['status'], 'finished_with_errors')
            self.assertIn('message 3: failed', record['errors'])
            self.assertTrue((repeat/'finished.json').exists())

    def test_last_multi_turn_waiting_keeps_the_run_incomplete(self):
        self.select(case='jp-jsonl-history-multi-turn')
        self.env['ABLATION_TEST_FAULT'] = 'waiting-last'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_full/repeat-1'
        messages = json.loads((repeat/'evidences/messages.json').read_text())
        self.assertTrue(all(row['sent_at'] for row in messages))
        self.assertEqual(messages[-1]['status'], 'waiting')
        self.assertIsNone(messages[-1]['turn_ended_at'])
        self.assertEqual(json.loads((repeat/'result.json').read_text())['status'], 'incomplete')
        self.assertFalse((repeat/'finished.json').exists())

    def test_terminal_failures_skip_and_settings_or_session_mismatch_fail(self):
        self.select()
        self.env['ABLATION_TEST_FAULT'] = 'failed'
        self.assertEqual(self.invoke().returncode, 1)
        resumed = self.invoke()
        self.assertEqual(resumed.returncode, 1)
        self.assertIn('[skip]', resumed.stdout)
        self.config['case_ids'] = ['jp-jsonl-history-multi-turn']; self.save()
        self.env['ABLATION_TEST_FAULT'] = 'ariadne-id'
        mismatch = self.invoke(batch='wrong-session')
        self.assertIn('changed or omitted the session ID', mismatch.stdout)
        self.config['modes'][0]['id'] = 'ariadne_summary_only_context'; self.save()
        self.env['ABLATION_TEST_FAULT'] = 'unsupported-flags'
        ignored = self.invoke(batch='wrong-mode')
        self.assertEqual(ignored.returncode, 1)
        self.assertIn('Ariadne start failed', ignored.stdout)

    def test_skill_only_rejects_workflow_in_initial_material(self):
        workspace = self.root/'workspace'; (workspace/'.ariadne/nodes').mkdir(parents=True)
        with self.assertRaisesRegex(run.RunError, 'already contains a workflow'):
            run.install_mode({'id': 'ariadne_skill_only'}, workspace)
        self.assertTrue((workspace/'.ariadne/nodes').exists())


    def test_no_imports_or_runtime_paths_reference_other_tool_implementations(self):
        directory = Path(run.__file__).parent
        for name in ('run.py', 'adapters.py', 'process_guard.py', 'isolate.py', '__init__.py'):
            path = directory/name
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                modules = [node.module or ''] if isinstance(node, ast.ImportFrom) else [n.name for n in node.names] if isinstance(node, ast.Import) else []
                for module in modules:
                    self.assertFalse(module.startswith(('run_scripts.runner', 'run_scripts.collector', 'run_scripts.evaluator')), (path, module))
        self.assertEqual(run.PROCESS_GUARD.parent, directory)

    @unittest.skipUnless(shutil.which('ariadne'), 'installed Ariadne required')
    def test_installed_ariadne_accepts_each_mode_via_cli_without_model_calls(self):
        for mode in run.MODE_SETTINGS:
            workspace = self.root/mode/'workspace'; workspace.mkdir(parents=True)
            evidence = workspace.parent/'evidences'; evidence.mkdir()
            runtime = workspace.parent/'.runtime'; runtime.mkdir()
            run.install_mode({'id': mode}, workspace)

            async def call(argv, name):
                from run_scripts.ablation.isolate import command as isolate_command
                launch = isolate_command(argv, workspace.parent, run.ROOT, self.env, name=name)
                result = subprocess.run(launch, env=self.env, cwd=workspace, capture_output=True, timeout=30)
                output = evidence/f'{name}.stdout'
                output.write_bytes(result.stdout)
                output.with_suffix('.stderr').write_bytes(result.stderr)
                return result.returncode, output

            adapter = Ariadne({'id': mode}, workspace, evidence, runtime, call)
            self.assertEqual(adapter.args('start')[0], 'ariadne')
            asyncio.run(adapter.start())
            for number in (1, 2):
                response = asyncio.run(adapter.send(number, '/status'))
                self.assertEqual(response['session_id'], adapter.session)
            invocations = [json.loads(line) for line in (evidence/'cli-invocations.jsonl').read_text().splitlines()]
            self.assertEqual([row['command'] for row in invocations], ['start', 'submit', 'submit'])
            self.assertTrue(all(row['accepted'] for row in invocations))
            self.assertTrue(all(row['exit_code'] == 0 for row in invocations))
            self.assertTrue((runtime/'ariadne/sessions'/adapter.session/'session.json').is_file())

    def test_forced_cleanup_continues_all_modes_and_preserves_failed_turns(self):
        modes = list(self.config['modes'])
        guard = self.root/'fast-guard.py'
        guard.write_text(Path(run.__file__).with_name('process_guard.py').read_text().replace(
            'EXIT_GRACE = 60', 'EXIT_GRACE = 0.4'))
        launcher = ("import sys; from pathlib import Path; "
                    f"sys.path.insert(0, {str(Path(run.__file__).resolve().parents[2])!r}); "
                    "from run_scripts.ablation import run as runner; "
                    "runner.PROCESS_GUARD = Path(sys.argv[1]); "
                    "raise SystemExit(runner.main(sys.argv[2:]))")
        for mode in modes:
            for failed in (False, True):
                with self.subTest(mode=mode['id'], failed=failed):
                    self.config['modes'] = [mode]
                    self.config['case_ids'] = ['jp-jsonl-history-multi-turn']
                    self.save()
                    batch = mode['id'] + ('-failed' if failed else '-success')
                    env = dict(self.env, ABLATION_TEST_FAULT=
                               'forced-cleanup-failed' if failed else 'forced-cleanup')
                    result = subprocess.run(
                        [sys.executable, '-B', '-c', launcher, str(guard), str(self.exp),
                         batch, '--batch-root', str(self.batches)],
                        env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, int(failed), result.stdout+result.stderr)
                    repeat = self.batches/batch/'jp-jsonl-history-multi-turn'/mode['id']/'repeat-1'
                    evidence = repeat/'evidences'
                    turns = [json.loads(line) for line in (evidence/'turns.jsonl').read_text().splitlines()]
                    self.assertEqual([t['message_order'] for t in turns], list(range(1, 10)))
                    self.assertEqual([t['status'] for t in turns],
                                     ['success']*6 + ['failed' if failed else 'success'] + ['success']*2)
                    self.assertEqual(turns[6]['exit_code'], int(failed))
                    self.assertEqual(json.loads((repeat/'finished.json').read_text())['status'],
                                     'finished_with_errors' if failed else 'finished')
                    self.assertFalse((evidence/'commands/turn-07.guard.json').exists())
                    cleanup = json.loads((evidence/'commands/turn-07.cleanup.json').read_text())
                    self.assertEqual(cleanup['status'], 'cleaned_up')
                    self.assertEqual(cleanup['command_exit_code'], int(failed))
                    self.assertNotIn('error', cleanup)
                    pid = int((repeat/'workspace/residual.pid').read_text())
                    profile = json.loads((evidence/'commands/turn-07.pid-isolation.json').read_text())
                    self.assertEqual(cleanup['pid_scope'], 'pid_namespace')
                    self.assertEqual(cleanup['pid_namespace'], profile['pid_namespace'])
                    self.assertFalse(run.alive({'pid':profile['host_namespace_init_pid'],
                                            'pid_start':profile['host_namespace_init_start']}),
                                     'namespace init was not reaped')
                    self.assertEqual(cleanup['processes'][0]['pid'], pid)
                    self.assertFalse((repeat/'.child.json').exists())
                    navigation = json.loads((evidence/'collect-input.json').read_text())
                    self.assertEqual(len(navigation['delivery_snapshots']),
                                     len(json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']))

    def test_natural_descendant_exit_allows_eighth_and_ninth_messages(self):
        self.select(case='jp-jsonl-history-multi-turn')
        self.env['ABLATION_TEST_FAULT'] = 'short-lived-descendant'
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_full/repeat-1'
        evidence = repeat/'evidences'
        turns = [json.loads(line) for line in (evidence/'turns.jsonl').read_text().splitlines()]
        self.assertEqual([row['message_order'] for row in turns], list(range(1, 10)))
        self.assertTrue(all(row['status'] == 'success' for row in turns))
        self.assertEqual(json.loads((repeat/'finished.json').read_text())['status'], 'finished')
        self.assertIn('waiting up to 60 seconds', (evidence/'commands/turn-07.stderr').read_text())
        self.assertFalse((evidence/'commands/turn-07.guard.json').exists())
        self.assertFalse((repeat/'.child.json').exists())
        navigation = json.loads((evidence/'collect-input.json').read_text())
        self.assertEqual(len(navigation['delivery_snapshots']),
                         len(json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']))

    def test_sigterm_and_parent_death_reap_detached_children(self):
        self.select()
        self.env['ABLATION_TEST_FAULT'] = 'hang-with-detached-child'
        for sig, batch in [(signal.SIGTERM, 'sigterm'), (signal.SIGKILL, 'parent-death')]:
            proc = subprocess.Popen(self.argv(batch), env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            child = None
            try:
                repeat = self.batches/batch/'jp-jsonl-clean/ariadne_full/repeat-1'
                ready = repeat/'workspace/detached.pid'
                deadline = time.monotonic()+10
                while time.monotonic() < deadline and not ready.exists():
                    time.sleep(0.02)
                self.assertTrue(ready.exists())
                child = namespace_host_process(repeat, 'turn-01', int(ready.read_text()))
                proc.send_signal(sig); proc.wait(timeout=10)
                deadline = time.monotonic()+10
                while time.monotonic() < deadline and (run.alive(child) or run.role_running(self.batches/batch, 'run')):
                    time.sleep(0.02)
                self.assertFalse(run.alive(child), f'detached child {child} survived {sig}')
                self.assertFalse(run.role_running(self.batches/batch, 'run'), 'supervisor did not release its lease after cleanup')
                with run.batch_lock(self.batches/batch):
                    pass
            finally:
                if proc.poll() is None:
                    proc.kill(); proc.wait()
                if child is not None and run.alive(child):
                    os.kill(child['pid'], signal.SIGKILL)


if __name__ == '__main__':
    unittest.main()
