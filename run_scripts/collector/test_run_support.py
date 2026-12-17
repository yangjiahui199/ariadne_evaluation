"""Test the shared mode registry and ablation evidence rules."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from run_scripts.collector import run_support as support
from run_scripts.runner.postprocess import source_signature


class RunSupportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def archived_job(self):
        repeat = self.root/'case/native_traex/repeat-1'
        (repeat/'evidences').mkdir(parents=True)
        job = SimpleNamespace(root=repeat, mode='native_traex',
                              identity={'case_id': 'case', 'mode': 'native_traex', 'repeat': 1})
        run = dict(job.identity, run_id='batch/case/native_traex/repeat-1', status='failed',
                   started_at='2026-11-25T00:00:00Z', ended_at='2026-11-25T00:00:01Z')
        (repeat/'evidences/collect-input.json').write_text(json.dumps({'run': run}))
        (repeat/'evidences/messages.json').write_text('[]')
        result = dict(status='incomplete', started_at=run['started_at'], ended_at='2026-11-25T00:00:01.001Z')
        (repeat/'result.json').write_text(json.dumps(result))
        return job, run, result

    def test_archived_run_validates_identity_status_and_actual_bounds(self):
        job, run, result = self.archived_job()
        self.assertTrue(support.execution_ready(job.root))
        self.assertEqual(support.execution_manifest(job)['run'], run)
        for field, value, error in [('case_id', 'other', 'identity'),
                                    ('status', 'finished', 'status'),
                                    ('ended_at', '2026-11-25T00:00:02Z', 'bounds'),
                                    ('ended_at', None, 'actual UTC')]:
            with self.subTest(field=field, value=value):
                (job.root/'evidences/collect-input.json').write_text(json.dumps({'run': {**run, field: value}}))
                with self.assertRaisesRegex(support.RunError, error):
                    support.execution_manifest(job)

    def test_missing_finalization_and_pending_cleanup_are_not_ready(self):
        job, run, result = self.archived_job()
        for value in [{**result, 'ended_at': None}, {**result, 'status': 'running'}]:
            (job.root/'result.json').write_text(json.dumps(value))
            self.assertFalse(support.execution_ready(job.root))
        (job.root/'result.json').write_text(json.dumps(result))
        (job.root/'.child.json').write_text('{}')
        self.assertFalse(support.execution_ready(job.root))
        (job.root/'.child.json').unlink()
        (job.root/'evidences/messages.json').unlink()
        self.assertFalse(support.execution_ready(job.root))

    def test_result_changes_invalidate_only_fallback_execution_signatures(self):
        job, run, result = self.archived_job()
        original = source_signature(job, 'collect')
        (job.root/'result.json').write_text(json.dumps({**result, 'errors': ['guard cleanup']}))
        self.assertNotEqual(source_signature(job, 'collect'), original)
        (job.root/'finished.json').write_text(json.dumps({**job.identity, 'status': 'finished'}))
        legacy = source_signature(job, 'collect')
        (job.root/'result.json').write_text(json.dumps(result))
        self.assertEqual(source_signature(job, 'collect'), legacy)

    def test_registry_covers_both_runners_without_expanding_either(self):
        from run_scripts.runner.run import MODES as original
        from run_scripts.ablation.run import MODES as ablation
        self.assertEqual(support.EFFECTIVENESS_MODES, original)
        self.assertEqual(support.ABLATION_MODES, ablation)
        self.assertEqual(support.MODES, original | ablation)
        self.assertEqual(len(original), 4)
        self.assertEqual(len(ablation), 4)
        self.assertEqual(len(support.MODES), 8)

    def test_original_modes_do_not_get_ablation_specific_validation(self):
        repeat = self.root/'original'; (repeat/'evidences').mkdir(parents=True)
        (repeat/'evidences/cli-invocations.jsonl').write_text('not an ablation record')
        report = {'run': {'mode': 'native_traex'}, 'completion_interceptions': {'coverage': 'unknown', 'events': []}}
        support.validate_completion_mode(report, repeat)

    def test_abnormal_waiting_response_requires_multi_turn_dispatch_policy(self):
        repeat = self.root/'waiting'
        (repeat/'evidences/commands').mkdir(parents=True)
        (repeat/'case_snapshot').mkdir()
        mode = 'ariadne_full'
        row = dict(exit_code=70, command='submit', mode=mode, session_id='session-waiting',
                   stdout_path='evidences/commands/turn-01.stdout', accepted=True)
        raw = {'command':'submit', 'result':{'session_id':'session-waiting', 'status':'waiting',
               'latest_session_status':'waiting', 'turn':{'session_id':'session-waiting', 'turn_id':'turn-1'}}}
        output = repeat/row['stdout_path']
        output.write_text(json.dumps(raw))
        installation = repeat/'evidences/ablation.json'
        installation.write_text(json.dumps({'mode':mode, 'allow_waiting_for_multi_turn':True}))
        case = repeat/'case_snapshot/case.json'
        case.write_text(json.dumps({'messages':[{'order':1}]}))
        self.assertFalse(support.cli_response_accepted(row, repeat))
        case.write_text(json.dumps({'messages':[{'order':1}, {'order':2}]}))
        self.assertTrue(support.cli_response_accepted(row, repeat))
        self.assertEqual(json.loads(output.read_text())['result']['status'], 'waiting')
        installation.write_text(json.dumps({'mode':mode, 'allow_waiting_for_multi_turn':False}))
        self.assertFalse(support.cli_response_accepted(row, repeat))
        installation.write_text(json.dumps({'mode':mode, 'allow_waiting_for_multi_turn':True}))
        raw['result']['turn']['session_id'] = 'foreign-session'
        output.write_text(json.dumps(raw))
        self.assertFalse(support.cli_response_accepted(row, repeat))

    def test_waiting_dispatch_checkpoint_is_verified_from_original_response(self):
        repeat = self.root/'dispatch'
        (repeat/'evidences/commands').mkdir(parents=True)
        (repeat/'case_snapshot').mkdir()
        mode = 'ariadne_full'
        stamp = lambda n: f'2026-11-25T00:00:{n:02d}Z'
        installation = repeat/'evidences/ablation.json'
        installation.write_text(json.dumps({'mode':mode, 'allow_waiting_for_multi_turn':True}))
        case = repeat/'case_snapshot/case.json'
        case.write_text(json.dumps({'messages':[{'order':1,'type':'text','task':'first'},
                                               {'order':2,'type':'text','task':'second'}]}))
        original = [{'message_order':1,'status':'waiting','session_id':'session-one','turn_id':'turn-one',
                     'turn_ended_at':None,'cli_returned_at':stamp(3),'sent_at':stamp(0),
                     'received_at':stamp(1),'responded_at':stamp(2)}, {'message_order':2,'status':'success'}]
        (repeat/'evidences/messages.json').write_text(json.dumps(original))
        row = {'command':'submit','mode':mode,'stdout_path':'evidences/commands/turn-01.stdout',
               'exit_code':0,'response_verified':True,'session_id':'session-one','observed_at':stamp(3),
               'argv':['ariadne','submit','--','first']}
        (repeat/'evidences/cli-invocations.jsonl').write_text(json.dumps(row)+'\n')
        response = {'command':'submit','result':{'session_id':'session-one','status':'waiting',
                    'latest_session_status':'waiting','turn':{'session_id':'session-one','turn_id':'turn-one'}}}
        output = repeat/row['stdout_path']; output.write_text(json.dumps(response))
        self.assertEqual(support.waiting_dispatch_boundaries(mode, repeat), {'1':stamp(3)})
        self.assertIsNone(json.loads((repeat/'evidences/messages.json').read_text())[0]['turn_ended_at'])
        from copy import deepcopy
        for artifact, field, value, reason in [
            ('response', 'status', 'success', 'does not prove'),
            ('response', 'latest_session_status', 'success', 'does not prove'),
            ('response', 'session_id', 'foreign', 'does not prove'),
            ('turn', 'turn_id', 'foreign', 'does not prove'),
            ('invocation', 'response_verified', False, 'not verified'),
            ('invocation', 'exit_code', -9, 'not verified'),
            ('invocation', 'argv', ['ariadne', 'submit', '--', 'different'], 'planned input'),
            ('message', 'turn_ended_at', stamp(3), 'not an actual turn ending'),
            ('message', 'cli_returned_at', stamp(1), 'before its recorded activity'),
        ]:
            with self.subTest(artifact=artifact, field=field):
                changed_response, changed_row, changed_messages = deepcopy(response), deepcopy(row), deepcopy(original)
                target = {'response':changed_response['result'], 'turn':changed_response['result']['turn'],
                          'invocation':changed_row, 'message':changed_messages[0]}[artifact]
                target[field] = value
                output.write_text(json.dumps(changed_response))
                (repeat/'evidences/cli-invocations.jsonl').write_text(json.dumps(changed_row)+'\n')
                (repeat/'evidences/messages.json').write_text(json.dumps(changed_messages))
                with self.assertRaisesRegex(support.RunError, reason):
                    support.waiting_dispatch_boundaries(mode, repeat)
        output.write_text(json.dumps(response))
        (repeat/'evidences/cli-invocations.jsonl').write_text(json.dumps(row)+'\n')
        (repeat/'evidences/messages.json').write_text(json.dumps(original))
        installation.write_text(json.dumps({'mode':mode,'allow_waiting_for_multi_turn':False}))
        self.assertEqual(support.waiting_dispatch_boundaries(mode, repeat), {})
        self.assertEqual(support.waiting_dispatch_boundaries('ariadne_traex', repeat), {})
        # New effectiveness runs opt in independently of ablation evidence.
        mode = 'ariadne_traex'
        policy = repeat/'evidences/dispatch-policy.json'
        policy.write_text(json.dumps({'mode':mode, 'allow_waiting_for_multi_turn':True}))
        row['mode'] = mode
        (repeat/'evidences/cli-invocations.jsonl').write_text(json.dumps(row)+'\n')
        self.assertEqual(support.waiting_dispatch_boundaries(mode, repeat), {'1':stamp(3)})
        del response['command']
        output.write_text(json.dumps(response))
        self.assertEqual(support.waiting_dispatch_boundaries(mode, repeat), {'1':stamp(3)})
        abnormal = dict(row, exit_code=70)
        self.assertTrue(support.cli_response_accepted(abnormal, repeat))
        for command in ['start', 'cancel', None]:
            with self.subTest(command=command):
                response['command'] = command
                output.write_text(json.dumps(response))
                self.assertFalse(support.cli_response_accepted(abnormal, repeat))
                with self.assertRaisesRegex(support.RunError, 'does not prove'):
                    support.waiting_dispatch_boundaries(mode, repeat)
        response['command'] = 'submit'
        response['result']['status'] = 'success'
        output.write_text(json.dumps(response))
        with self.assertRaisesRegex(support.RunError, 'does not prove'):
            support.waiting_dispatch_boundaries(mode, repeat)
        response['result']['status'] = 'waiting'
        output.write_text(json.dumps(response))
        original[0]['turn_ended_at'] = stamp(3)
        (repeat/'evidences/messages.json').write_text(json.dumps(original))
        with self.assertRaisesRegex(support.RunError, 'not an actual turn ending'):
            support.waiting_dispatch_boundaries(mode, repeat)
        policy.unlink()
        self.assertEqual(support.waiting_dispatch_boundaries(mode, repeat), {})

    def test_extra_evidence_changes_all_input_signatures(self):
        from types import SimpleNamespace
        repeat = self.root/'repeat'; (repeat/'evidences').mkdir(parents=True)
        original = SimpleNamespace(root=repeat, mode='native_traex')
        ablation = SimpleNamespace(root=repeat, mode='ariadne_full')
        old_original = source_signature(original, 'collect')
        old_ablation = source_signature(ablation, 'collect')
        (repeat/'evidences/ablation.json').write_text('{}')
        self.assertNotEqual(source_signature(original, 'collect'), old_original)
        self.assertNotEqual(source_signature(ablation, 'collect'), old_ablation)

    def test_completion_diagnostic_uses_accepted_cli_flags(self):
        repeat = self.root/'direct'; (repeat/'evidences').mkdir(parents=True)
        mode = 'ariadne_no_objective_completion'
        report = {'run': {'mode': mode}, 'completion_interceptions': {'coverage': 'unknown', 'events': []}}
        path = repeat/'evidences/cli-invocations.jsonl'
        row = dict(schema_version='ariadne.ablation.cli-invocation.v1', mode=mode, command='submit',
                   accepted=True, exit_code=0, cli_options=['submit', '--no-objective-runtime'])
        path.write_text(json.dumps(row)+'\n')
        with self.assertRaisesRegex(support.RunError, 'disabled Completion must be not_applicable'):
            support.validate_completion_mode(report, repeat)
        report['completion_interceptions']['coverage'] = 'not_applicable'
        support.validate_completion_mode(report, repeat)
        row['cli_options'] = ['submit']
        path.write_text(json.dumps(row)+'\n')
        with self.assertRaisesRegex(support.RunError, 'enabled Completion cannot be marked not_applicable'):
            support.validate_completion_mode(report, repeat)
        row['accepted'] = False
        row['exit_code'] = 64
        path.write_text(json.dumps(row)+'\n')
        with self.assertRaisesRegex(support.RunError, 'accepted start/submit'):
            support.validate_completion_mode(report, repeat)
        row.update(accepted=True, exit_code=0, command='start', session_id='session-fake',
                   cli_options=['start', '--no-objective-runtime'])
        path.write_text(json.dumps(row)+'\n')
        report['messages'] = [{'message_order': 1}]
        with self.assertRaisesRegex(support.RunError, 'incomplete CLI evidence'):
            support.validate_completion_mode(report, repeat)
        report['completion_interceptions']['coverage'] = 'unknown'
        support.validate_completion_mode(report, repeat)


    def test_old_exit_error_records_require_matching_terminal_response(self):
        repeat = self.root/'old'; (repeat/'evidences').mkdir(parents=True)
        output = repeat/'evidences/submit.stdout'
        row = dict(command='submit', session_id='session-fake', exit_code=70,
                   accepted=False, stdout_path='evidences/submit.stdout')
        self.assertFalse(support.cli_response_accepted(row, repeat))
        response = dict(command='submit', result=dict(session_id='session-fake', status='success',
                        latest_session_status='success', turn=dict(session_id='session-fake', turn_id='turn-1')))
        output.write_text(json.dumps(response))
        self.assertTrue(support.cli_response_accepted(row, repeat))
        response['result']['session_id'] = 'different'
        output.write_text(json.dumps(response))
        self.assertFalse(support.cli_response_accepted(row, repeat))
        response['result'].update(session_id='session-fake', status='waiting', latest_session_status='waiting')
        output.write_text(json.dumps(response))
        self.assertFalse(support.cli_response_accepted(row, repeat))
        output.write_text('invalid JSON')
        self.assertFalse(support.cli_response_accepted(row, repeat))


    def test_completion_diagnostic_uses_actual_startup_evidence(self):
        repeat = self.root/'repeat'; (repeat/'evidences').mkdir(parents=True)
        mode = 'ariadne_no_objective_completion'
        report = {'run': {'mode': mode}, 'completion_interceptions': {'coverage': 'unknown', 'events': []}}
        support.validate_completion_mode(report, repeat)  # Missing trace cannot prove disabled.
        path = repeat/'evidences/runtime-starts.jsonl'
        row = dict(schema_version='ariadne.ablation.startup.v1', mode=mode, objective_runtime_enabled=False)
        path.write_text(json.dumps(row)+'\n')
        with self.assertRaisesRegex(support.RunError, 'disabled Completion must be not_applicable'):
            support.validate_completion_mode(report, repeat)
        report['completion_interceptions']['coverage'] = 'not_applicable'
        support.validate_completion_mode(report, repeat)
        row['objective_runtime_enabled'] = True
        path.write_text(json.dumps(row)+'\n')
        with self.assertRaisesRegex(support.RunError, 'enabled Completion cannot be marked not_applicable'):
            support.validate_completion_mode(report, repeat)
        report['completion_interceptions']['coverage'] = 'unknown'
        support.validate_completion_mode(report, repeat)
