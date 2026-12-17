from copy import deepcopy
import unittest

from analysis.audit_completion_logs import corrected_records, inspect_events


class CompletionLogTests(unittest.TestCase):
    def events(self, status='incomplete_continue'):
        outcome = 'ask.created' if status == 'waiting_user' else 'routing.decided'
        return [dict(seq=1, type='turn.received'),
                dict(seq=2, type='routing.decided', completion_gate_id='gate', execution_state_id='exec',
                     decision=dict(action='end')),
                dict(seq=3, type='completion_gate.evaluated', completion_gate_id='gate',
                     objective_trace_id='trace', execution_state_id='exec', status=status, created_at='time'),
                dict(seq=4, type=outcome, execution_state_id='exec'),
                dict(seq=5, type='execution_state.finished', execution_state_id='exec')]

    def test_continuation_and_waiting_user_are_interceptions(self):
        for status in ('incomplete_continue', 'waiting_user'):
            gates, intercepted = inspect_events(self.events(status))
            self.assertEqual(len(gates), 1)
            self.assertEqual(len(intercepted), 1)
            self.assertEqual(intercepted[0]['objective_trace_id'], 'trace')

    def test_complete_and_terminal_failure_are_not_interceptions(self):
        for status in ('complete', 'blocked', 'failed_irrecoverable'):
            self.assertEqual(inspect_events(self.events(status))[1], [])

    def test_finished_log_without_gate_has_verified_zero(self):
        events = [dict(seq=1, type='turn.received'), dict(seq=2, type='execution_state.finished')]
        self.assertEqual(inspect_events(events), ([], []))

    def test_sequence_gap_is_rejected(self):
        events = self.events()
        events[2]['seq'] = 99
        with self.assertRaisesRegex(ValueError, 'continuous'):
            inspect_events(events)

    def test_truncated_log_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'termination'):
            inspect_events(self.events()[:-1])

    def test_gate_without_matching_router_is_rejected(self):
        events = self.events()
        events[2]['completion_gate_id'] = 'other'
        with self.assertRaisesRegex(ValueError, 'matching Router'):
            inspect_events(events)

    def test_continuation_without_followup_is_rejected(self):
        events = self.events()
        events[3]['type'] = 'runtime_output.emitted'
        with self.assertRaisesRegex(ValueError, 'continuation'):
            inspect_events(events)

    def test_correction_preserves_scores_and_existing_alias_ids(self):
        gates, interceptions = inspect_events(self.events())
        row = dict(root_events_path='run/evidences/ariadne/sessions/root/events.jsonl',
                   collected_path='run/collection/collected.json', event_count=5, terminal_status='success',
                   completion_evaluations=gates, interceptions=interceptions)
        collection = dict(completion_interceptions=dict(events=[dict(event_id='trace')]),
                          limitations=['Unrelated limitation'], run=dict(status='finished'))
        score = dict(scores=dict(total=97), reliable_complete=False,
                     metrics=dict(completion_blocked_count=None, completion_blocked_coverage='partial'))
        original = deepcopy((collection, score))
        updated_collection, updated_score = corrected_records(collection, score, row)
        self.assertEqual((collection, score), original)
        self.assertEqual(updated_collection['completion_interceptions']['events'], [{'event_id': 'trace'}])
        self.assertEqual(updated_score['scores'], score['scores'])
        self.assertEqual(updated_score['reliable_complete'], score['reliable_complete'])
        self.assertEqual(updated_score['metrics']['completion_blocked_count'], 1)


if __name__ == '__main__':
    unittest.main()
