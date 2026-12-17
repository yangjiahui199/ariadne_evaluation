import json
from pathlib import Path
import tempfile
import unittest

from run_scripts.collector.wait_observations import background_bound
from run_scripts.evaluator.check_score import instant


class NativeBackgroundBoundTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = 'evidences/trae/sessions/session.jsonl'
        self.relative = Path(self.source).with_suffix('.artifacts') / 'background-tasks/shell-7.snapshot.json'
        self.path = self.root / self.relative
        self.path.parent.mkdir(parents=True)
        self.snapshot = dict(version=1, kind='shell', task_id='7', status='interrupted',
                             updated_at='2026-01-01T00:00:06Z')
        self.tool = dict(call_id='call-1', command='sleep 300', submitted_at='2026-01-01T00:00:00Z',
                         observations=[dict(path=self.source, line=4)])
        self.events = {(self.source, 4): dict(payload=dict(type='function_call_output', call_id='call-1',
                                                        output='Command running in background with ID: 7.'))}
        self.cutoff = instant('2026-01-01T01:00:00Z')

    def proof(self):
        self.path.write_text(json.dumps(self.snapshot))
        return background_bound(self.tool, self.events, self.root, self.cutoff)

    def test_interrupted_process_gives_upper_bound_not_requested_sleep(self):
        proof = self.proof()
        self.assertEqual(proof['upper_seconds'], 6)
        self.assertEqual(proof['terminal_status'], 'interrupted')

    def test_running_snapshot_does_not_prove_an_end(self):
        self.snapshot['status'] = 'running'
        self.assertIsNone(self.proof())

    def test_wrong_process_does_not_prove_an_end(self):
        self.snapshot['task_id'] = '8'
        self.assertIsNone(self.proof())

    def test_future_terminal_cannot_fill_an_earlier_checkpoint(self):
        self.snapshot['updated_at'] = '2026-01-01T02:00:00Z'
        self.assertIsNone(self.proof())

    def test_terminal_before_submission_is_rejected(self):
        self.snapshot['updated_at'] = '2025-12-31T23:59:59Z'
        self.assertIsNone(self.proof())

    def test_wrong_tool_output_is_rejected(self):
        self.events[self.source, 4]['payload']['call_id'] = 'other-call'
        self.assertIsNone(self.proof())


if __name__ == '__main__':
    unittest.main()
