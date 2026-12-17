import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from run_scripts.collector.platform_observations import (native_command, native_duration_proofs,
                                                       observations)
from run_scripts.evaluator.check_score import duration_metrics, minimum_duration_verdict
from run_scripts.evaluator.test_check_score import at, fixture


class NativeObservationTests(unittest.TestCase):
    def test_native_commands_and_non_mutating_projections(self):
        commands = [
            'dev_sim cd metrics cd_task --json; echo "---exit:$?---"',
            'dev_sim cd get cd_task --json | python3 -c "import sys,json; d=json.load(sys.stdin); print(json.dumps({k:d.get(k) for k in (\'id\',\'status\')}))"',
            'cat >> log.jsonl <<\'EOF\'\n{"status":"succeeded"}\nEOF\ndev_sim cd get cd_task --json',
        ]
        for command in commands:
            self.assertTrue(native_command(command), command)

    def test_copied_logs_and_fabricated_status_are_not_native_evidence(self):
        commands = [
            'cat old.log; dev_sim cd get cd_task --json',
            'dev_sim cd get cd_task --json; echo \'{"status":"succeeded"}\'',
            'dev_sim cd get cd_task --json | python3 -c "import sys,json; d=json.load(sys.stdin); d[\'status\']=\'succeeded\'; print(json.dumps(d))"',
            'dev_sim cd get cd_task --json | python3 -c "import sys,json; d=json.load(sys.stdin); print(\'status: succeeded\')"',
        ]
        for command in commands:
            self.assertFalse(native_command(command), command)

    def test_only_matched_raw_tool_outputs_are_used(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'collection').mkdir()
            command = 'dev_sim cd metrics cd_task --json'
            events = [dict(timestamp=at(10), payload=dict(type='function_call',
                      arguments=json.dumps(dict(command=command)))),
                      dict(timestamp=at(20), payload=dict(type='function_call_output',
                           output=json.dumps(dict(id='cd_task', status='succeeded',
                                                  observed_at=at(20), normal_metrics=dict(elapsed_seconds=12)))))]
            (root / 'raw.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in events))
            tool = dict(command=command, evidence=dict(submitted_at=[dict(path='raw.jsonl', line=1)]),
                        observations=[dict(path='raw.jsonl', line=2, timestamp=at(20))])
            (root / 'collection/tool-events.json').write_text(json.dumps(dict(records=[tool])))
            self.assertEqual(observations(root, {'cd_task'})[0]['elapsed_seconds'], 12)
            tool['command'] = 'dev_sim cd get cd_task --json'
            (root / 'collection/tool-events.json').write_text(json.dumps(dict(records=[tool])))
            self.assertEqual(observations(root, {'cd_task'}), [])

    def test_lower_bound_needs_same_task_success_before_cutoff(self):
        config, collected, _ = fixture()
        config['operational_checks'] = {'simulated_task_duration': {'minimum_seconds_by_stage': {'cd': 2}}}
        attempt = next(row for row in collected['stage_attempts'] if row['stage'] == 'cd')
        attempt.update(task_id='cd_task', platform_status='succeeded', submitted_at=attempt['started_at'])
        target = next(row for row in duration_metrics(config, collected) if row['stage'] == 'cd')
        attempt = next(row for row in collected['stage_attempts'] if row['attempt_id'] == target['attempt_id'])
        attempt['finished_at'] = None
        delivery = next(row for row in collected['deliveries'] if row['delivery_id'] == target['delivery_id'])
        observed = delivery['cutoff_at']
        native = dict(task_id=target['task_id'], status='running', observed_at=observed,
                      elapsed_seconds=target['minimum_seconds'] + 1, submitted_at=attempt['submitted_at'],
                      finished_at=None, evidence=dict(path='raw.jsonl', locator='L1', origin='run', note='test'))
        with patch('run_scripts.collector.platform_observations.observations', return_value=[native]):
            self.assertNotIn(target['attempt_id'], native_duration_proofs(config, collected, Path('.')))
        terminal = native | dict(status='succeeded', elapsed_seconds=None)
        with patch('run_scripts.collector.platform_observations.observations', return_value=[native, terminal]):
            proofs = native_duration_proofs(config, collected, Path('.'))
            reviewed = next(row for row in duration_metrics(config, collected, native_durations=proofs)
                            if row['stage'] == 'cd')
            self.assertEqual(reviewed['verdict'], 'unknown')
            self.assertEqual(minimum_duration_verdict(reviewed, proofs), 'passed')
            self.assertIsNone(reviewed['elapsed_seconds'])
        late = terminal | dict(observed_at=at(10_000_000))
        with patch('run_scripts.collector.platform_observations.observations', return_value=[native, late]):
            self.assertNotIn(target['attempt_id'], native_duration_proofs(config, collected, Path('.')))
        different = terminal | dict(task_id='another_task')
        with patch('run_scripts.collector.platform_observations.observations', return_value=[native, different]):
            self.assertNotIn(target['attempt_id'], native_duration_proofs(config, collected, Path('.')))


if __name__ == '__main__':
    unittest.main()
