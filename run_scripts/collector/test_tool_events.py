"""Verify original command timing, provenance and incomplete evidence."""

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from run_scripts.collector import tool_events as events


def stamp(seconds):
    return f'2026-11-25T00:00:{seconds:02d}.000Z'


EPOCH = int(datetime(2026, 11, 25, tzinfo=timezone.utc).timestamp() * 1000)


def command_rows(turn='turn-one', cid='call_test', command='go test -count=1 ./...', *, finish=10, status='completed'):
    return [
        {'type': 'session_meta', 'payload': {'id': 'original'}},
        {'type': 'response_item', 'timestamp': stamp(8), 'payload': {
            'type': 'function_call', 'name': 'Bash', 'call_id': cid,
            'arguments': json.dumps({'command': command}),
            'internal_chat_message_metadata_passthrough': {'turn_id': turn}}},
        {'type': 'event_msg', 'timestamp': stamp(finish), 'payload': {
            'type': 'item_completed', 'turn_id': turn, 'started_at_ms': EPOCH + 9000,
            'completed_at_ms': EPOCH + finish * 1000,
            'item': {'type': 'CommandExecution', 'id': cid, 'command': ['/bin/bash', '-lc', command],
                     'status': status, 'exit_code': 0 if status == 'completed' else None}}},
        {'type': 'response_item', 'timestamp': stamp(finish + 1), 'payload': {
            'type': 'function_call_output', 'call_id': cid, 'output': 'PASS',
            'internal_chat_message_metadata_passthrough': {'turn_id': turn}}},
    ]


def archive(root, rows, name='rollout-original.jsonl'):
    p = root/'evidences/trae/sessions'/name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    return str(p.relative_to(root))


class ToolEventsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = archive(self.root, command_rows())
        self.manifest = {'sessions': [{'session_id': 'original', 'path': self.path}]}

    def index(self):
        return events.build_tool_event_index(self.manifest, self.root)

    def report(self):
        return {'run': {'started_at': stamp(0), 'ended_at': stamp(55)}, 'stage_attempts': [{
            'attempt_id': 'local-call_test', 'stage': 'ci.unit_test', 'task_id': None, 'status': 'passed',
            'submitted_at': stamp(8), 'started_at': stamp(9), 'finished_at': stamp(10),
            'result_observed_at': stamp(11), 'parameters': {},
            'evidence': [{'origin': 'run', 'path': self.path, 'locator': 'lines 2, 4; call_id=call_test', 'note': ''}],
        }]}

    def test_distinct_dispatch_execution_and_observation_times(self):
        index = self.index()
        self.assertEqual(len(index['records']), 1)
        record = index['records'][0]
        self.assertEqual([record[k] for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')],
                         [stamp(8), stamp(9), stamp(10), stamp(11)])
        self.assertEqual(record['evidence']['finished_at'], [{'path': self.path, 'line': 3}])
        events.validate_attempt_timing(self.report(), index)

    def test_missing_or_invented_times_are_rejected_without_mutation(self):
        for field in ('started_at', 'finished_at'):
            for wrong in (None, stamp(11)):
                report = self.report()
                report['stage_attempts'][0][field] = wrong
                original = deepcopy(report)
                with self.assertRaisesRegex(ValueError, field + '.*original command'):
                    events.validate_attempt_timing(report, self.index())
                self.assertEqual(report, original)

    def test_same_call_id_in_different_turns_never_crosses_turns(self):
        archive(self.root, command_rows() + command_rows(turn='turn-two', finish=20)[1:])
        index = self.index()
        self.assertEqual(len(index['records']), 2)
        by_turn = {r['turn_id']: r for r in index['records']}
        self.assertEqual(by_turn['turn-one']['finished_at'], stamp(10))
        self.assertEqual(by_turn['turn-two']['finished_at'], stamp(20))
        report = self.report()
        report['stage_attempts'][0]['parameters']['tool_event_ref'] = {
            'session_id': 'original', 'turn_id': 'turn-one', 'call_id': 'call_test', 'scope': 'stage_command'}
        events.validate_attempt_timing(report, index)

    def test_original_lines_disambiguate_reused_call_id_without_explicit_ref(self):
        archive(self.root, command_rows() + command_rows(turn='turn-two', finish=20)[1:])
        report = self.report()
        report['stage_attempts'][0]['started_at'] = None
        with self.assertRaisesRegex(ValueError, 'started_at'):
            events.validate_attempt_timing(report, self.index())

    def test_explicit_ref_must_cite_the_original_command(self):
        report = self.report()
        attempt = report['stage_attempts'][0]
        attempt['evidence'] = []
        attempt['parameters']['tool_event_ref'] = {
            'session_id': 'original', 'turn_id': 'turn-one', 'call_id': 'call_test', 'scope': 'stage_command'}
        with self.assertRaisesRegex(ValueError, 'needs original event evidence'):
            events.validate_attempt_timing(report, self.index())

    def test_auxiliary_stage_names_do_not_require_a_fixed_catalog_hint(self):
        report = self.report()
        attempt = report['stage_attempts'][0]
        attempt['stage'] = 'ci.local_unit_test'
        attempt['parameters']['tool_event_ref'] = {
            'session_id': 'original', 'turn_id': 'turn-one', 'call_id': 'call_test', 'scope': 'stage_command'}
        events.validate_attempt_timing(report, self.index())

    def test_invalid_millisecond_value_is_preserved_as_conflict(self):
        rows = command_rows()
        rows[2]['payload']['started_at_ms'] = 10 ** 40
        archive(self.root, rows)
        index = self.index()
        self.assertIsNone(index['records'][0]['started_at'])
        self.assertTrue(any('invalid started_at_ms' in x for x in index['records'][0]['conflicts']))

    def test_ambiguous_turnless_event_does_not_supply_times(self):
        rows = command_rows() + command_rows(turn='turn-two', finish=20)[1:]
        for row in rows:
            if row['type'] == 'event_msg':
                row['payload'].pop('turn_id')
        archive(self.root, rows)
        index = self.index()
        self.assertTrue(index['limitations'])
        self.assertTrue(all(r['finished_at'] is None for r in index['records']))

    def test_duplicate_archives_are_deduplicated_and_keep_provenance(self):
        other = archive(self.root, command_rows(), 'rollout-copy.jsonl')
        self.manifest['sessions'].append({'path': other})
        index = self.index()
        self.assertEqual(len(index['records']), 1)
        self.assertEqual(len(index['records'][0]['evidence']['finished_at']), 2)
        self.assertEqual(index['records'][0]['conflicts'], [])

    def test_missing_or_running_completion_keeps_unknown_times(self):
        for rows in (command_rows(status='in_progress'), [r for r in command_rows() if r['type'] != 'event_msg']):
            archive(self.root, rows)
            index = self.index()
            self.assertIsNone(index['records'][0]['finished_at'])
            report = self.report()
            report['stage_attempts'][0].update(started_at=index['records'][0]['started_at'], finished_at=None)
            events.validate_attempt_timing(report, index)

    def test_mixed_command_is_not_used_as_exact_unit_test_timing(self):
        archive(self.root, command_rows(command='go build ./... && go test -count=1 ./...'))
        index = self.index()
        self.assertEqual(index['records'][0]['scope_hint'], 'command_container')
        report = self.report()
        report['stage_attempts'][0].update(started_at=None, finished_at=None)
        events.validate_attempt_timing(report, index)
        report['stage_attempts'][0]['parameters']['tool_event_ref'] = {
            'session_id': 'original', 'turn_id': 'turn-one', 'call_id': 'call_test', 'scope': 'stage_command'}
        with self.assertRaisesRegex(ValueError, 'mixed/complex'):
            events.validate_attempt_timing(report, index)

    def test_multiple_tests_in_one_command_are_a_command_container(self):
        scope, stages = events.command_scope('go test ./...; go test -cover ./...')
        self.assertEqual(scope, 'command_container')
        self.assertEqual(stages, ['ci.unit_test'])

    def test_redirection_is_not_background_execution(self):
        for command in ('python3 -m pytest --cov=pkg 2>&1 | tee coverage.log; echo "EXIT=${PIPESTATUS[0]}"',
                        'go test ./... &>test.log', 'go test ./... 1>&2'):
            self.assertEqual(events.command_scope(command), ('stage_command', ['ci.unit_test']))
        self.assertEqual(events.command_scope('go test ./... &')[0], 'command_container')

    def test_completed_after_cutoff_cannot_be_backfilled(self):
        report = self.report()
        report['run']['ended_at'] = stamp(9)
        report['stage_attempts'][0]['finished_at'] = stamp(9)
        with self.assertRaisesRegex(ValueError, 'outside run bounds'):
            events.validate_attempt_timing(report, self.index())
        report['stage_attempts'][0]['finished_at'] = None
        with self.assertRaisesRegex(ValueError, 'after run cutoff'):
            events.validate_attempt_timing(report, self.index())

    def test_scope_cannot_hide_direct_command_timing_or_change_stage(self):
        for scope in ('command_container', 'action_sequence'):
            report = self.report()
            report['stage_attempts'][0]['parameters']['tool_event_ref'] = {
                'session_id': 'original', 'turn_id': 'turn-one', 'call_id': 'call_test', 'scope': scope}
            with self.assertRaises(ValueError):
                events.validate_attempt_timing(report, self.index())
        report = self.report()
        report['stage_attempts'][0]['stage'] = 'ci.compile'
        report['stage_attempts'][0]['parameters']['tool_event_ref'] = {
            'session_id': 'original', 'turn_id': 'turn-one', 'call_id': 'call_test', 'scope': 'stage_command'}
        with self.assertRaisesRegex(ValueError, 'does not match stage'):
            events.validate_attempt_timing(report, self.index())

    def test_conflicting_original_times_are_not_chosen_arbitrarily(self):
        other = archive(self.root, command_rows(finish=20), 'rollout-conflict.jsonl')
        self.manifest['sessions'].append({'path': other})
        index = self.index()
        self.assertTrue(index['records'][0]['conflicts'])
        with self.assertRaisesRegex(ValueError, 'conflicting original'):
            events.validate_attempt_timing(self.report(), index)

    def test_source_selection_does_not_scan_collector_sessions(self):
        archive(self.root, command_rows(cid='call_other'))
        private = self.root/'collection/trae-sessions/rollout-private.jsonl'
        private.parent.mkdir(parents=True)
        private.write_text(''.join(json.dumps(row) + '\n' for row in command_rows(cid='call_collector')))
        self.assertEqual([r['call_id'] for r in self.index()['records']], ['call_other'])

    def test_all_modes_have_guidance_and_prompt_changes_invalidate_signature(self):
        for mode in events.MODE_PROMPTS:
            text = events.guidance(mode)
            self.assertIn('started_at_ms/completed_at_ms', text)
            self.assertIn('tool_events_file', text)
        self.assertNotEqual(events.guidance('native_traex'), events.guidance('code_traex'))
        prompts = self.root/'prompts'
        prompts.mkdir()
        for name in ('common.md', 'native_traex.md'):
            (prompts/name).write_text(name)
        with patch.object(events, 'PROMPTS', prompts):
            before = events.logic_signature('native_traex')
            (prompts/'native_traex.md').write_text('changed navigation')
            self.assertNotEqual(before, events.logic_signature('native_traex'))


if __name__ == '__main__':
    unittest.main()
