"""End-to-end orchestration tests with local fake runtimes (no model calls)."""

import asyncio
from contextlib import redirect_stderr, redirect_stdout
import fcntl
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from run import DEPENDS, BatchBusy, BatchProgress, RunError, alive, command, group_alive, pending_jobs, plan, progress_step


RUN = Path(__file__).with_name('run.py')

FAKE = r'''
import atexit, json, os, subprocess, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path
kind, *args = sys.argv[1:]
home = Path(os.environ['TRAECLI_HOME'])
with (Path.cwd()/'home-seen.jsonl').open('a') as stream:
    stream.write(json.dumps({'runtime_home':str(home), 'user_id':json.loads((home/'auth.json').read_text())['trae']['user_id']})+'\n')
text = sys.stdin.read()
if kind == 'code':
    assert args[:3] == ['--workspace', str(Path.cwd()), '--task-file'] and len(args) == 4
    if args[3] != '-':
        assert not text
        text = Path(args[3]).read_text(encoding='utf-8')
activity = Path(os.environ['BENCH_TEST_ACTIVITY'])
def event(delta):
    with activity.open('a') as log:
        log.write(str(delta)+'\n')
event(1)
atexit.register(event, -1)
time.sleep(0.02)
fault = os.environ.get('BENCH_TEST_FAULT')
if fault == 'hang-with-detached-child':
    ready = Path.cwd()/'detached.pid'
    child = 'import os, sys, time; from pathlib import Path; p=Path(sys.argv[1]); t=p.with_suffix(".tmp"); t.write_text(str(os.getpid())); t.replace(p); time.sleep(60)'
    subprocess.Popen([sys.executable, '-c', child, str(ready)], start_new_session=True)
    time.sleep(60)
if fault == 'git-ceiling':
    assert subprocess.run(['git','rev-parse','--show-toplevel'], capture_output=True).returncode != 0
if kind == 'ariadne':
    assert '--router' not in args
    assert args[args.index('--project-root')+1] == str(Path.cwd())
    installed = Path.cwd()/'.ariadne'
    baseline = Path(os.environ['BENCH_TEST_ARIADNE'])
    for relative in ('routers/dev_flow/default/index.yaml', 'nodes/dev_flow/ci_test/output.schema.json',
                     'nodes/dev_flow/implement/prompts/main.md', 'nodes/dev_flow/requirement_plan/prompts/main.md'):
        assert (installed/relative).read_bytes() == (baseline/relative).read_bytes(), relative
    sid = 'session-fake'
    sessions = Path(args[args.index('--ariadne-home')+1])/'sessions'/sid
    sessions.mkdir(parents=True, exist_ok=True)
    (sessions/'session.json').write_text(json.dumps({'session_id': sid}))
    if args[0] == 'start':
        assert not text
        print(json.dumps({'session_id': sid, 'status':'idle'}))
    else:
        assert args[args.index('--session-id')+1]==sid
        assert not text
        text, = args[args.index('--')+1:]
        turns = sessions/'turns.jsonl'
        number = len(turns.read_text().splitlines())+1 if turns.is_file() else 1
        with turns.open('a') as log:
            log.write(json.dumps(text)+'\n')
        if fault == 'short-lived-descendant' and number == 7:
            subprocess.Popen([sys.executable, '-c',
                              'import time; time.sleep(1)'], start_new_session=True)
        agent_id = 'thread-'+uuid.uuid4().hex
        agent_rollout = home/'sessions'/('rollout-'+agent_id+'.jsonl')
        agent_rollout.parent.mkdir(parents=True,exist_ok=True)
        agent_rollout.write_text(json.dumps({'type':'session_meta','payload':{'id':agent_id,'cwd':str(Path.cwd())}})+'\n')
        agent_trace = sessions/'attempts'/str(number); agent_trace.mkdir(parents=True)
        (agent_trace/'stdout.jsonl').write_text(json.dumps({'type':'thread.started','thread_id':agent_id})+'\n')
        (Path.cwd()/'last-message.txt').write_text(text)
        waiting = (fault in {'waiting', 'waiting-mismatch', 'waiting-no-turn',
                            'waiting-bad-id', 'waiting-wrong-command'}
                   or (fault == 'waiting-middle' and number in {1, 2, 5})
                   or (fault == 'waiting-legacy' and number == 1)
                   or (fault == 'waiting-last' and number == 9)
                   or (fault == 'failed-then-waiting' and number == 3))
        status = 'waiting' if waiting else 'failed' if (
            (fault == 'forced-cleanup-failed' and number == 7)
            or (fault == 'failed-then-waiting' and number == 2)) else 'success'
        actual = 'different' if fault == 'ariadne-id' and number == 2 else sid
        turn = {'turn_id':f'turn-{number}', 'session_id':actual}
        if fault == 'waiting-bad-id':
            turn['turn_id'] = 42
        outputs = []
        if waiting:
            outputs.append({'session_id':actual, 'turn_id':turn['turn_id'], 'kind':'ask',
                            'message':'waiting for the next instruction',
                            'created_at':datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')})
        else:
            turn['terminal_output'] = {'message':'done'}
        payload = {'result':{'session_id':actual,
            'status':status, 'latest_session_status':'running' if fault == 'waiting-mismatch' else status,
            'turn':None if fault == 'waiting-no-turn' else turn, 'outputs':outputs}}
        if fault != 'waiting-legacy':
            payload['command'] = 'start' if fault == 'waiting-wrong-command' else 'submit'
        print(json.dumps(payload))
else:
    sid = args[args.index('resume')+1] if 'resume' in args else 'thread-'+uuid.uuid4().hex
    sess = Path(os.environ['TRAECLI_HOME'])/'sessions'/('rollout-'+sid+'.jsonl')
    sess.parent.mkdir(parents=True, exist_ok=True)
    if kind != 'code':
        assert args[:9] == ['exec', '--json', '--sandbox', 'workspace-write',
                            '--dangerously-bypass-approvals-and-sandbox', '--skip-git-repo-check',
                            '-C', str(Path.cwd()), '-o']
        assert args[10:] == (['resume', sid, '-'] if sess.exists() else ['-'])
    if not sess.exists():
        sess.write_text(json.dumps({'type':'session_meta','payload':{'id':'other' if fault == 'rollout-id' else sid,'cwd':str(Path.cwd())}})+'\n')
    with sess.open('a') as log:
        log.write(json.dumps(text)+'\n')
    number = len(sess.read_text().splitlines()) - 1
    if kind == 'code':
        number = len(list((Path.cwd()/'artifacts/dev-flow/code-flow').glob('fake-*'))) + 1
        trace = Path.cwd()/'artifacts/dev-flow/code-flow'/('fake-'+str(number))
        trace.mkdir(parents=True)
        sub = trace/'prepare'; sub.mkdir(); (sub/'final.md').write_text('done')
        (sub/'events.jsonl').write_text(json.dumps({'type':'thread.started','thread_id':sid})+'\n')
        (trace/'input.md').write_text(text, encoding='utf-8')
        print('Logs: '+str(trace))
        if fault == 'code-no-marker':
            sys.exit(70)
        (trace/'turn-result.json').write_text(json.dumps({'schema_version':'code_flow.turn.v1',
                                                'status':'failed' if fault == 'forced-cleanup-failed' and number == 7 else 'success',
                                                'ended_at':'2026-01-01T00:00:00Z'}))
        if fault == 'code-inconsistent':
            sys.exit(1)
    else:
        Path(args[args.index('-o')+1]).write_text('done')
        is_resume = 'resume' in args
        if fault != 'trae-no-start' or not is_resume:
            print(json.dumps({'type':'thread.started','thread_id':'other' if fault == 'trae-id' and is_resume else sid}))
        print(json.dumps({'type':'turn.failed' if fault == 'trae-failed' or
                         (fault == 'forced-cleanup-failed' and number == 7) else 'turn.completed'}))
        if fault == 'trae-failed':
            sys.exit(1)
if fault in {'forced-cleanup', 'forced-cleanup-failed'} and locals().get('number') == 7:
    ready = Path.cwd()/'residual.pid'
    subprocess.Popen([sys.executable, '-c',
                      'import os,sys,time; from pathlib import Path; Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(180)',
                      str(ready)], start_new_session=True)
    while not ready.exists():
        time.sleep(0.01)
    sys.exit(1 if fault == 'forced-cleanup-failed' else 0)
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
        fake = self.root/'fake.py'
        fake.write_text(FAKE)
        self.exp = self.root/'experiment'
        self.exp.mkdir()
        self.batches = self.root/'batches'
        self.activity = self.root/'activity.log'
        self.env = dict(os.environ, TRAE_HOME=str(self.root/'no-shared-config'), TRAECLI_HOME=str(self.root/'no-auth'),
                        BENCH_TEST_ACTIVITY=str(self.activity), BENCH_TEST_ARIADNE=str(DEPENDS/'.ariadne'))
        self.auth_home = self.root/'no-auth'
        self.auth_home.mkdir()
        (self.auth_home/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':'test-user'}}))
        self.config = dict(experiment_id='test', description='fake runtimes', repeat=1, trae_homes=[dict(id='test', home=str(self.auth_home), concurrency=2)],
            case_ids=['jp-jsonl-clean','more-itertools-strict-venv-already-exists','jp-jsonl-history-multi-turn'],
            modes=[dict(id=mode, command=[sys.executable,str(fake),backend])
                   for mode, backend in [('ariadne_traex','ariadne'),('traex_skill','trae'),
                                         ('native_traex','trae'),('code_traex','code')]])
        (self.exp/'experiment.json').write_text(json.dumps(self.config))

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
        return subprocess.run([sys.executable,'-B',str(RUN),str(self.exp),batch,'--batch-root',str(self.batches),*extra],
                              env=self.env,capture_output=True,text=True,timeout=60)

    def select(self, mode, case='jp-jsonl-history-multi-turn', **options):
        selected = next(m for m in self.config['modes'] if m['id'] == mode)
        (self.exp/'experiment.json').write_text(json.dumps(dict(self.config, modes=[selected], case_ids=[case], **options)))

    def test_batch_defaults_to_shell_working_directory(self):
        self.select('native_traex', 'jp-jsonl-clean')
        cwd = self.root/'runs-here'
        cwd.mkdir()
        argv = [sys.executable, '-B', str(RUN), str(self.exp), 'cwd-batch']
        preview = subprocess.run([*argv, '--dry-run'], cwd=cwd, env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertFalse((cwd/'cwd-batch').exists())
        result = subprocess.run(argv, cwd=cwd, env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertTrue((cwd/'cwd-batch/jp-jsonl-clean/native_traex/repeat-1/finished.json').is_file())
        self.assertFalse(self.batches.exists())

    def test_experiment_defaults_and_no_timeout_options(self):
        path = self.exp/'experiment.json'
        config = dict(self.config, modes=[{'id': 'native_traex'}, {'id': 'traex_skill', 'git_baseline': False}])
        path.write_text(json.dumps(config))
        _, jobs = plan(self.exp)
        self.assertEqual({job.mode['id']: job.mode['git_baseline'] for job in jobs},
                         {'native_traex': True, 'traex_skill': False})
        path.write_text(json.dumps(dict(config, git_baseline=False)))
        _, jobs = plan(self.exp)
        self.assertTrue(all(not job.mode['git_baseline'] for job in jobs))
        for legacy, reason in (
            ({'timeout_seconds': 3600}, 'remove mode timeout_seconds'),
            ({'trae_args': ['--shell-tool-timeout', '10m']}, 'remove --shell-tool-timeout'),
            ({'trae_args': ['--shell-tool-timeout=10m']}, 'remove --shell-tool-timeout'),
        ):
            path.write_text(json.dumps(dict(config, modes=[dict(id='native_traex', **legacy)])))
            with self.assertRaisesRegex(RunError, reason):
                plan(self.exp)

    def test_command_waits_for_exit_without_deadline(self):
        child_file = self.root/'.child.json'
        argv = [sys.executable, '-c', 'import sys, time; time.sleep(0.15); print(sys.stdin.read())']
        with (self.root/'.lock').open('w') as lock, patch('run.asyncio.wait_for') as wait_for:
            code, output = asyncio.run(command(argv, self.root, self.env, self.root/'command',
                                               child_file, lock.fileno(), prompt='finished'))
            wait_for.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual(output.read_text().strip(), 'finished')
        self.assertFalse(child_file.exists())

    def test_layout_setup_multiturn_evidence_and_resume(self):
        preview = self.invoke('--dry-run')
        self.assertEqual(preview.returncode,0,preview.stderr)
        self.assertEqual(json.loads(preview.stdout)['planned'],12)
        self.assertFalse(self.batches.exists())
        result = self.invoke()
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        batch=self.batches/'demo'
        self.assertEqual(len(list(batch.glob('*/*/repeat-1/finished.json'))),12)
        active = peak = 0
        for event in self.activity.read_text().splitlines():
            active += int(event)
            self.assertGreaterEqual(active, 0)
            peak = max(peak, active)
        self.assertEqual(active, 0)
        self.assertLessEqual(peak, self.config['trae_homes'][0]['concurrency'])
        multi=batch/'jp-jsonl-history-multi-turn'
        for mode in ('ariadne_traex','traex_skill','native_traex','code_traex'):
            rep=multi/mode/'repeat-1'; evidence=rep/'evidences'
            self.assertTrue((rep/'case_snapshot/case.json').is_file())
            messages=json.loads((evidence/'messages.json').read_text())
            self.assertEqual([m['message_order'] for m in messages],list(range(1,10)))
            self.assertTrue(all(a['turn_ended_at']<=b['sent_at'] for a,b in zip(messages,messages[1:])))
            self.assertEqual(len(list((evidence/'delivery-snapshots').iterdir())),8)
            sessions = json.loads((evidence/'collect-input.json').read_text())['sessions']
            if mode == 'ariadne_traex':
                self.assertEqual(len(sessions), 1+len(messages))
                self.assertEqual({m['session_id'] for m in messages}, {'session-fake'})
                self.assertEqual({m['session_id_source'] for m in messages}, {'ariadne.start.session_id'})
                self.assertEqual(len({m['turn_id'] for m in messages}), 9)
                snapshot = rep/'case_snapshot'
                case = json.loads((snapshot/'case.json').read_text(encoding='utf-8'))
                expected = [(snapshot/row['path']).read_text(encoding='utf-8')
                            for row in sorted(case['messages'], key=lambda row: row['order'])]
                prompts = [json.loads(line) for line in
                           (evidence/'ariadne/sessions/session-fake/turns.jsonl').read_text().splitlines()]
                self.assertEqual(prompts, expected)
            elif mode in {'traex_skill', 'native_traex'}:
                self.assertEqual(len(sessions), 1)
                self.assertEqual(len({m['session_id'] for m in messages}),1)
                self.assertEqual({m['session_id_source'] for m in messages}, {'trae.thread.started.thread_id'})
                rollout = evidence/messages[-1]['session_evidence']
                self.assertEqual(rep/sessions[0]['path'], rollout)
                prompts = [json.loads(line) for line in rollout.read_text().splitlines()[1:]]
                snapshot = rep/'case_snapshot'
                case = json.loads((snapshot/'case.json').read_text(encoding='utf-8'))
                expected = [(snapshot/row['path']).read_text(encoding='utf-8')
                            for row in sorted(case['messages'], key=lambda row: row['order'])]
                self.assertEqual(prompts, expected)
            else:
                self.assertTrue(all(m['session_id'] is None for m in messages))
        code_repeat = multi/'code_traex/repeat-1'
        traces = code_repeat/'evidences/dev-flow/code-flow'
        snapshot = code_repeat/'case_snapshot'
        case = json.loads((snapshot/'case.json').read_text())
        for message in case['messages']:
            received = (traces/f'fake-{message["order"]}/input.md').read_text(encoding='utf-8')
            original = (snapshot/message['path']).read_text(encoding='utf-8')
            self.assertEqual(received, original)
        fault=batch/'more-itertools-strict-venv-already-exists/native_traex/repeat-1'
        self.assertTrue((fault/'workspace/.venv/bin/python').is_file())
        self.assertTrue((fault/'evidences/venv-before.json').is_file())
        self.assertTrue((multi/'traex_skill/repeat-1/workspace/.trae/skills/dev-flow/SKILL.md').is_file())
        self.assertTrue((multi/'native_traex/repeat-1/workspace/.trae/skills/dev-sim/SKILL.md').is_file())
        completed=batch/'jp-jsonl-clean/native_traex/repeat-1'
        (completed/'keep.txt').write_text('completed')
        (fault/'finished.json').unlink(); (fault/'remove.txt').write_text('interrupted')
        resumed=self.invoke()
        self.assertEqual(resumed.returncode,0,resumed.stderr+resumed.stdout)
        self.assertEqual(resumed.stdout.count('[skip]'),11)
        self.assertTrue((completed/'keep.txt').is_file())
        self.assertFalse((fault/'remove.txt').exists())
        self.assertTrue((fault/'finished.json').is_file())

    def test_unverified_turn_never_advances(self):
        for mode, fault, stopped_at, reason in (
            ('code_traex', 'code-no-marker', 1, 'without a terminal result'),
            ('code_traex', 'code-inconsistent', 1, 'inconsistent with exit'),
            ('ariadne_traex', 'ariadne-id', 2, 'changed or omitted the session ID'),
            ('traex_skill', 'trae-id', 2, 'resumed a different session'),
            ('native_traex', 'trae-no-start', 2, 'without a verified terminal turn and session ID'),
            ('native_traex', 'rollout-id', 1, 'expected exactly one persisted TRAE rollout'),
            ('ariadne_traex', 'waiting-mismatch', 1, 'no terminal turn'),
            ('ariadne_traex', 'waiting-no-turn', 1, 'did not identify this session'),
            ('ariadne_traex', 'waiting-bad-id', 1, 'did not identify this session'),
            ('ariadne_traex', 'waiting-wrong-command', 1, 'command does not match submit'),
        ):
            with self.subTest(fault=fault):
                self.select(mode)
                self.env['BENCH_TEST_FAULT'] = fault
                result = self.invoke(batch=fault)
                self.assertEqual(result.returncode, 1, result.stderr+result.stdout)
                rep = self.batches/fault/'jp-jsonl-history-multi-turn'/mode/'repeat-1'
                self.assertFalse((rep/'finished.json').exists())
                self.assertIn(reason, (rep/'result.json').read_text())
                rows = json.loads((rep/'evidences/messages.json').read_text())
                self.assertEqual([r['message_order'] for r in rows if r['sent_at']], list(range(1, stopped_at+1)))

    def test_ariadne_multi_turn_waiting_continues_without_fake_end_times(self):
        self.select('ariadne_traex')
        self.env['BENCH_TEST_FAULT'] = 'waiting-middle'
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_traex/repeat-1'
        evidence = repeat/'evidences'
        messages = json.loads((evidence/'messages.json').read_text())
        self.assertEqual(len(messages), 9)
        self.assertTrue(all(row['sent_at'] for row in messages))
        for number in [1, 2, 5]:
            waiting = messages[number-1]
            self.assertEqual(waiting['status'], 'waiting')
            self.assertIsNone(waiting['turn_ended_at'])
            self.assertTrue(waiting['cli_returned_at'])
            self.assertTrue(waiting['responded_at'])
            self.assertTrue(messages[number]['continued_after_waiting'])
            self.assertGreaterEqual(messages[number]['sent_at'], waiting['cli_returned_at'])
        self.assertEqual(json.loads((repeat/'result.json').read_text())['status'], 'finished')
        self.assertTrue((repeat/'finished.json').is_file())
        from run_scripts.collector.run_support import waiting_dispatch_boundaries
        self.assertEqual(waiting_dispatch_boundaries('ariadne_traex', repeat),
                         {str(n):messages[n-1]['cli_returned_at'] for n in [1, 2, 5]})
        config = json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())
        expected = {d['delivery_id'] for d in config['deliveries'] if max(d['message_orders']) == 2}
        snapshots = json.loads((evidence/'collect-input.json').read_text())['delivery_snapshots']
        self.assertTrue(expected)
        for snapshot in snapshots:
            if snapshot['delivery_id'] in expected:
                self.assertEqual(snapshot['boundary_event'], 'cli_returned_waiting')
                self.assertEqual(snapshot['snapshot_at'], messages[1]['cli_returned_at'])
                source = json.loads((repeat/'case_snapshot/case.json').read_text())['messages'][1]
                self.assertEqual((repeat/snapshot['path']/'last-message.txt').read_text(),
                                 (repeat/'case_snapshot'/source['path']).read_text())

    def test_ariadne_legacy_waiting_is_collectable_after_continuation(self):
        self.select('ariadne_traex')
        self.env['BENCH_TEST_FAULT'] = 'waiting-legacy'
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_traex/repeat-1'
        messages = json.loads((repeat/'evidences/messages.json').read_text())
        self.assertTrue(all(row['sent_at'] for row in messages))
        self.assertEqual(messages[0]['status'], 'waiting')
        self.assertIsNone(messages[0]['turn_ended_at'])
        raw = json.loads((repeat/'evidences/commands/turn-01.stdout').read_text())
        self.assertNotIn('command', raw)
        from run_scripts.collector.run_support import waiting_dispatch_boundaries
        self.assertEqual(waiting_dispatch_boundaries('ariadne_traex', repeat),
                         {'1':messages[0]['cli_returned_at']})
        self.assertTrue((repeat/'finished.json').is_file())

    def test_ariadne_waiting_rejects_non_string_turn_ids(self):
        from adapters import Ariadne
        output = self.root/'invalid-id.stdout'
        for turn_id in [42, True, {'id':'turn'}, ['turn'], '', None]:
            with self.subTest(turn_id=turn_id):
                async def call(*args, **kwargs):
                    output.write_text(json.dumps({'command':'submit', 'result':{
                        'session_id':'s', 'status':'waiting', 'latest_session_status':'waiting',
                        'turn':{'session_id':'s', 'turn_id':turn_id}}}))
                    return 0, output
                adapter = Ariadne({'id':'ariadne_traex'}, self.root, self.root, self.root, call)
                adapter.session = 's'
                with self.assertRaisesRegex(RunError, 'did not identify this session'):
                    asyncio.run(adapter.send(1, 'task', allow_waiting=True))

    def test_ariadne_explicit_response_command_must_match_submit(self):
        from adapters import Ariadne
        output = self.root/'invalid-command.stdout'
        for command_name in ['start', 'cancel', None]:
            with self.subTest(command=command_name):
                async def call(*args, **kwargs):
                    output.write_text(json.dumps({'command':command_name, 'result':{
                        'session_id':'s', 'status':'waiting', 'latest_session_status':'waiting',
                        'turn':{'session_id':'s', 'turn_id':'t'}}}))
                    return 0, output
                adapter = Ariadne({'id':'ariadne_traex'}, self.root, self.root, self.root, call)
                adapter.session = 's'
                with self.assertRaisesRegex(RunError, 'command does not match submit'):
                    asyncio.run(adapter.send(1, 'task', allow_waiting=True))

    def test_ariadne_single_turn_waiting_still_stops(self):
        self.select('ariadne_traex', 'jp-jsonl-clean')
        self.env['BENCH_TEST_FAULT'] = 'waiting'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-clean/ariadne_traex/repeat-1'
        self.assertEqual(json.loads((repeat/'result.json').read_text())['status'], 'incomplete')
        self.assertFalse((repeat/'finished.json').exists())

    def test_ariadne_last_multi_turn_waiting_keeps_run_incomplete(self):
        self.select('ariadne_traex')
        self.env['BENCH_TEST_FAULT'] = 'waiting-last'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_traex/repeat-1'
        messages = json.loads((repeat/'evidences/messages.json').read_text())
        self.assertTrue(all(row['sent_at'] for row in messages))
        self.assertEqual(messages[-1]['status'], 'waiting')
        self.assertIsNone(messages[-1]['turn_ended_at'])
        self.assertEqual(json.loads((repeat/'result.json').read_text())['status'], 'incomplete')
        self.assertFalse((repeat/'finished.json').exists())

    def test_ariadne_failed_message_before_waiting_keeps_error(self):
        self.select('ariadne_traex')
        self.env['BENCH_TEST_FAULT'] = 'failed-then-waiting'
        result = self.invoke()
        self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_traex/repeat-1'
        messages = json.loads((repeat/'evidences/messages.json').read_text())
        self.assertTrue(all(row['sent_at'] for row in messages))
        self.assertEqual(messages[1]['status'], 'failed')
        self.assertEqual(messages[2]['status'], 'waiting')
        record = json.loads((repeat/'result.json').read_text())
        self.assertEqual(record['status'], 'finished_with_errors')
        self.assertEqual(record['errors'], ['message 2: failed'])
        self.assertTrue((repeat/'finished.json').is_file())

    def test_ariadne_preserves_multiline_argument_and_reports_cli_error(self):
        from adapters import Ariadne
        text = '--not-an-option\n中文任务，包含 "quotes" 和 $literal\n最后一行\n'
        output = self.root/'turn-01.stdout'
        calls = []

        async def call(argv, name, **kwargs):
            calls.append((argv, name, kwargs))
            output.write_text(json.dumps({'result': {'session_id': 'session-test',
                'status': 'success', 'latest_session_status': 'success',
                'turn': {'session_id': 'session-test', 'turn_id': 'turn-test',
                         'terminal_output': {'message': 'done'}}}}))
            return 0, output

        adapter = Ariadne({'id': 'ariadne_traex'}, self.root, self.root, self.root, call)
        adapter.session = 'session-test'
        self.assertEqual(asyncio.run(adapter.send(1, text))['status'], 'success')
        self.assertEqual(calls[0][0][-2:], ['--', text])
        self.assertEqual(calls[0][2], {})

        async def rejected(*args, **kwargs):
            output.write_text('')
            output.with_suffix('.stderr').write_text('submit requires text\nUsage: ...')
            return 64, output

        adapter.call = rejected
        with self.assertRaisesRegex(RunError, 'exited 64: submit requires text'):
            asyncio.run(adapter.send(2, text))

    def test_ariadne_reads_matching_output_and_keeps_pending_ask_nonterminal(self):
        from adapters import Ariadne
        output = self.root/'output.stdout'
        async def call(argv, name, **kwargs):
            output.write_text(json.dumps({'result': dict(session_id='s', status='success', latest_session_status='success',
                turn=dict(session_id='s', turn_id='t'), outputs=[
                    dict(session_id='s', turn_id='old', kind='final', message='wrong turn'),
                    dict(session_id='s', turn_id='t', kind='final', message='actual reply')])}))
            return 0, output
        adapter = Ariadne({'id': 'ariadne_traex'}, self.root, self.root, self.root, call)
        adapter.session = 's'
        result = asyncio.run(adapter.send(1, 'task'))
        self.assertEqual(result['response'], 'actual reply')
        self.assertIsNotNone(result['responded_at'])
        async def ask(argv, name, **kwargs):
            output.write_text(json.dumps({'result': dict(session_id='s', status='waiting', latest_session_status='waiting',
                turn=dict(session_id='s', turn_id='t'), outputs=[dict(session_id='s', turn_id='t', kind='ask', message='need input')])}))
            return 0, output
        adapter.call = ask
        result = asyncio.run(adapter.send(2, 'task'))
        self.assertEqual(result['response'], 'need input')
        self.assertIsNotNone(result['responded_at'])
        self.assertIsNone(result['turn_ended_at'])

    def test_code_flow_always_uses_full_pipeline_and_fixed_traex(self):
        entry = DEPENDS/'.code_flow/run.py'
        spec = importlib.util.spec_from_file_location('test_code_flow_impl', entry)
        flow = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(flow)
        stub = self.root/'traex'
        stub.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
assert sys.argv[1:10] == ['exec', '--json', '--sandbox', 'workspace-write',
                         '--dangerously-bypass-approvals-and-sandbox', '--skip-git-repo-check',
                         '-C', str(Path.cwd()), '-o']
assert len(sys.argv) == 12 and sys.argv[-1] == '-'
assert sys.stdin.read() == 'only the current message'
event = os.environ['BENCH_STUB_EVENT']
if event != 'missing':
    print(json.dumps({'type':f'turn.{event}'}))
sys.exit(0 if event == 'completed' else 1)
''')
        stub.chmod(0o700)
        task_file = self.root/'task.md'
        text = 'only the current message'
        task_file.write_text(text, encoding='utf-8')
        for label, flags, event, expected, selected in (
            ('file', ['--task-file', str(task_file)], 'completed', 'success', {'ab_validate', 'cd_release'}),
            ('text', ['--task', text], 'completed', 'success', set()),
            ('stdin', ['--task-file', '-'], 'completed', 'success', set()),
            ('failed', ['--task', text], 'failed', 'failed', set()),
            ('missing', ['--task', text], 'missing', None, set()),
        ):
            with self.subTest(label=label):
                workspace = self.root/label
                workspace.mkdir()
                nodes = []

                def run_node(node, workspace, task, run_dir, lock, _requested):
                    nodes.append(node)
                    flow.run_traex(run_dir/node, workspace, task, lock)
                    if node == 'requirement_plan':
                        plan_dir = workspace/'artifacts/dev-flow/requirement-plans'
                        plan_dir.mkdir(parents=True)
                        (plan_dir/'result.json').write_text(json.dumps({'conclusion': 'succeeded',
                            'ab_required': 'ab_validate' in selected,
                            'cd_required': 'cd_release' in selected}))

                with (patch.object(flow, 'bootstrap_skills') as bootstrap,
                      patch.object(flow, 'run_node', side_effect=run_node),
                      patch.object(sys, 'argv', [str(entry), '--workspace', str(workspace), *flags]),
                      patch.object(sys, 'stdin', io.StringIO(text)),
                      patch.dict(os.environ, {'PATH': f'{self.root}:{os.environ["PATH"]}', 'BENCH_STUB_EVENT': event}),
                      redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors):
                    self.assertEqual(flow.main(), 0 if expected == 'success' else 1, errors.getvalue())
                    bootstrap.assert_called_once_with(workspace)
                self.assertEqual(nodes, (['prepare', 'requirement_plan', 'implement', 'ci_test', *sorted(selected)]
                                         if expected == 'success' else ['prepare']))
                trace, = (workspace/'artifacts/dev-flow/code-flow').glob('run-*')
                marker = trace/'turn-result.json'
                if expected is None:
                    self.assertFalse(marker.exists())
                else:
                    self.assertEqual(json.loads(marker.read_text())['status'], expected)

    def test_resume_retains_terminal_failures_in_stats(self):
        self.select('native_traex', 'jp-jsonl-clean')
        self.env['BENCH_TEST_FAULT'] = 'trae-failed'
        batch = self.batches/'demo'
        rep = batch/'jp-jsonl-clean/native_traex/repeat-1'
        self.assertEqual(self.invoke().returncode, 1)
        self.assertEqual(json.loads((rep/'finished.json').read_text())['status'], 'finished_with_errors')
        self.assertEqual(self.invoke().returncode, 1)
        meta = json.loads((batch/'meta.json').read_text())
        self.assertEqual((meta['status'], meta['errors'], meta['new_errors'], meta['skipped']),
                         ('finished_with_errors', 1, 0, 1))

    def test_workspace_does_not_discover_outer_git(self):
        subprocess.run(['git','init','-q',str(self.root)], check=True)
        self.select('native_traex', 'jp-jsonl-clean', git_baseline=False)
        self.env['BENCH_TEST_FAULT'] = 'git-ceiling'
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr+result.stdout)

    def test_forced_cleanup_continues_all_modes_and_preserves_failed_turns(self):
        modes = list(self.config['modes'])
        guard = self.root/'fast-guard.py'
        guard.write_text(RUN.with_name('process_guard.py').read_text().replace(
            'EXIT_GRACE = 60', 'EXIT_GRACE = 0.4'))
        launcher = ("import sys; from pathlib import Path; "
                    f"sys.path.insert(0, {str(RUN.resolve().parents[0])!r}); "
                    "import run as runner; "
                    "runner.PROCESS_GUARD = Path(sys.argv[1]); "
                    "raise SystemExit(runner.main(sys.argv[2:]))")
        for mode in modes:
            for failed in (False, True):
                with self.subTest(mode=mode['id'], failed=failed):
                    self.config['modes'] = [mode]
                    self.config['case_ids'] = ['jp-jsonl-history-multi-turn']
                    (self.exp/'experiment.json').write_text(json.dumps(self.config))
                    batch = mode['id'] + ('-failed' if failed else '-success')
                    env = dict(self.env, BENCH_TEST_FAULT=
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
                    self.assertFalse(alive({'pid':profile['host_namespace_init_pid'],
                                            'pid_start':profile['host_namespace_init_start']}),
                                     'namespace init was not reaped')
                    self.assertEqual(cleanup['processes'][0]['pid'], pid)
                    self.assertFalse((repeat/'.child.json').exists())
                    navigation = json.loads((evidence/'collect-input.json').read_text())
                    self.assertEqual(len(navigation['delivery_snapshots']),
                                     len(json.loads((repeat/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']))

    def test_natural_descendant_exit_allows_eighth_and_ninth_messages(self):
        self.select('ariadne_traex', 'jp-jsonl-history-multi-turn')
        self.env['BENCH_TEST_FAULT'] = 'short-lived-descendant'
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr+result.stdout)
        repeat = self.batches/'demo/jp-jsonl-history-multi-turn/ariadne_traex/repeat-1'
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

    def test_exited_leader_does_not_hide_term_ignoring_descendant(self):
        # The leader exits after the child installs SIG_IGN. Check both the
        # cleanup and the guard used on batch resume.
        self.select('native_traex', 'jp-jsonl-clean')
        _, jobs = plan(self.exp)
        batch = self.batches/'demo'
        repeat = batch/jobs[0].label
        repeat.mkdir(parents=True)
        pid_file = self.root/'descendant.pid'
        child_file = repeat/'.child.json'
        script = '''
import os, signal, sys, time
from pathlib import Path
path = Path(sys.argv[1])
if os.fork() == 0:
    os.setsid()
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    path.write_text(str(os.getpid()))
    time.sleep(180)
    os._exit(0)
while not path.exists():
    time.sleep(0.01)
'''
        async def check(lock):
            task = asyncio.create_task(command([sys.executable,'-c',script,str(pid_file)], self.root,
                                               self.env, self.root/'command', child_file, lock.fileno()))
            try:
                for _ in range(100):
                    if pid_file.is_file() and child_file.is_file():
                        break
                    await asyncio.sleep(0.01)
                owner = json.loads(child_file.read_text())
                detached = {'pid': int(pid_file.read_text())}
                self.assertTrue(alive(owner))
                self.assertTrue(alive(detached))
                with self.assertRaisesRegex(BatchBusy, 'previous child group is still active'):
                    pending_jobs(batch, jobs)
                code, _ = await task
                self.assertEqual(code, 0)
                self.assertFalse((self.root/'command.guard.json').exists())
                report = json.loads((self.root/'command.cleanup.json').read_text())
                self.assertEqual(report['status'], 'cleaned_up')
                self.assertNotIn('error', report)
                self.assertFalse(alive(detached))
                self.assertFalse(group_alive(owner))
                self.assertFalse(child_file.exists())
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
        guard = self.root/'fast-guard.py'
        guard.write_text(RUN.with_name('process_guard.py').read_text().replace(
            'EXIT_GRACE = 60', 'EXIT_GRACE = 0.5'))
        with (self.root/'.lock').open('w') as lock, patch('run.PROCESS_GUARD', guard):
            asyncio.run(check(lock))

    def test_interrupts_cleanup_detached_children_before_resuming(self):
        case, mode = 'jp-jsonl-clean', 'native_traex'
        self.select(mode, case)
        for sig, expected in ((signal.SIGINT, 130), (signal.SIGTERM, 143), (signal.SIGKILL, -9)):
            with self.subTest(signal=sig.name):
                batch = sig.name.lower()
                repeat = self.batches/batch/case/mode/'repeat-1'
                ready = repeat/'workspace/detached.pid'
                console = self.root/f'{batch}.log'
                argv = [sys.executable, '-B', str(RUN), str(self.exp), batch, '--batch-root', str(self.batches)]
                with console.open('w') as out, subprocess.Popen(
                    argv, env=dict(self.env, BENCH_TEST_FAULT='hang-with-detached-child'), stdout=out,
                    stderr=subprocess.STDOUT,
                ) as proc:
                    try:
                        deadline = time.monotonic() + 10
                        while not ready.is_file() and proc.poll() is None and time.monotonic() < deadline:
                            time.sleep(0.05)
                        self.assertTrue(ready.is_file(), console.read_text())
                        owner = json.loads((repeat/'.child.json').read_text())
                        detached = namespace_host_process(repeat, 'turn-01', int(ready.read_text()))
                        self.assertTrue(alive(detached))
                        self.assertEqual(self.invoke(batch=batch).returncode, 75)
                        proc.send_signal(sig)
                        self.assertEqual(proc.wait(timeout=10), expected, console.read_text())
                        if sig != signal.SIGKILL:
                            log = console.read_text()
                            self.assertIn(f'received {"Ctrl-C (SIGINT)" if sig == signal.SIGINT else "SIGTERM"}', log)
                            self.assertIn('cleaning up local subprocesses', log)
                            self.assertIn('waiting up to 30s', log)
                        while (alive(owner) or alive(detached)) and time.monotonic() < deadline:
                            time.sleep(0.05)
                        self.assertFalse(alive(detached), console.read_text())
                        self.assertFalse(alive(owner), console.read_text())
                        self.assertFalse((repeat/'finished.json').exists())
                    finally:
                        if proc.poll() is None:
                            proc.terminate()
                            proc.wait(timeout=20)
                result = self.invoke(batch=batch)
                self.assertEqual(result.returncode, 0, result.stderr+result.stdout)
                self.assertIn('rebuild incomplete repeat', result.stdout)
                self.assertFalse(ready.exists())
                self.assertTrue((repeat/'finished.json').is_file())

    def test_heartbeat_reports_active_step_and_file(self):
        async def heartbeat():
            async with BatchProgress('run', self.root, 2, 1) as progress:
                with progress.job('case/mode/repeat-1', self.root):
                    progress_step('launch test', self.root/'test.stdout')
                    await asyncio.sleep(0.03)

        with patch('run.PROGRESS_INTERVAL', 0.01), redirect_stdout(io.StringIO()) as out:
            asyncio.run(heartbeat())
        self.assertIn('heartbeat', out.getvalue())
        self.assertIn('active=1 pending=1', out.getvalue())
        self.assertIn('test.stdout', out.getvalue())

    def test_live_pid_and_lock_refuse_to_run(self):
        batch=self.batches/'demo'; batch.mkdir(parents=True)
        (batch/'meta.json').write_text(json.dumps({'pid':os.getpid()}))
        self.assertEqual(self.invoke().returncode,75)
        (batch/'meta.json').unlink()
        with (batch/'.batch.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            self.assertEqual(self.invoke().returncode,75)


if __name__ == '__main__':
    unittest.main()
