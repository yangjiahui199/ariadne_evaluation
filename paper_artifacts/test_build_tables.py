import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_tables


class ComponentScoreTests(unittest.TestCase):
    def scores(self):
        return dict(requirements=24.02202380952381, stages=49.50857142857143, order=24.4,
                    max_requirements=25.0, max_stages=50.0, max_order=25.0,
                    total=97.93059523809524, max_total=100.0)

    def test_reads_exact_raw_points(self):
        scores = self.scores()
        components = build_tables.score_components(scores)
        self.assertEqual(components['requirement_score'], scores['requirements'])
        self.assertEqual(components['stage_score'], scores['stages'])
        self.assertEqual(components['order_score_max'], 25.0)

    def test_rejects_wrong_budget(self):
        scores = self.scores()
        scores['max_stages'] = 60.0
        with self.assertRaises(ValueError):
            build_tables.score_components(scores)

    def test_rejects_inconsistent_total(self):
        scores = self.scores()
        scores['total'] += 1.0
        with self.assertRaises(ValueError):
            build_tables.score_components(scores)

    def test_rejects_out_of_range_component(self):
        scores = self.scores()
        scores['order'] = 26.0
        with self.assertRaises(ValueError):
            build_tables.score_components(scores)

    def test_rejects_non_numeric_component(self):
        scores = self.scores()
        scores['requirements'] = True
        with self.assertRaises(ValueError):
            build_tables.score_components(scores)

    def test_cases_receive_equal_weight(self):
        records = [dict(case_id='first', score=10), dict(case_id='first', score=10),
                   dict(case_id='second', score=4)]
        self.assertEqual(build_tables.case_average(records, 'score'), 7)


class ExecutedNodeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        patcher = patch.object(build_tables, 'ROOT', self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.record = dict(score_path='batch/example/evaluation/score.json')
        self.session = self.root / 'batch/example/evidences/ariadne/sessions/session_1'
        (self.session / 'steps').mkdir(parents=True)
        self.write_json(self.session / 'session.json', dict(session_id='session_1'))
        self.entries = []

    def write_json(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def add_step(self, step_id, attempt_count=1, status='completed', started=True):
        self.entries.append(dict(step_id=step_id, node_ref='task/agent'))
        attempts = [step_id + '_attempt_' + str(index) for index in range(attempt_count)]
        self.write_json(self.session / 'steps' / (step_id + '.json'),
                        dict(step_id=step_id, session_id='session_1', node_ref='task/agent',
                             attempt_ids=attempts, status=status))
        for attempt_id in attempts:
            self.write_json(self.session / 'attempts' / attempt_id / 'attempt.json',
                            dict(attempt_id=attempt_id, step_id=step_id, session_id='session_1',
                                 started_at='2026-12-04T07:26:43.888Z' if started else None))
        (self.session / 'steps_index.jsonl').write_text(
            ''.join(json.dumps(entry) + '\n' for entry in self.entries))
        self.write_json(self.session / 'steps_index.meta.json', dict(indexed_step_count=len(self.entries)))

    def test_repeated_node_in_distinct_steps_counts_twice(self):
        self.add_step('step_1')
        self.add_step('step_2')
        count, sources = build_tables.executed_nodes(self.record)
        self.assertEqual(count, 2)
        self.assertEqual(sources[0]['indexed_steps'], 2)
        self.assertEqual(sources[0]['step_index_sha256'],
                         build_tables.digest(sources[0]['step_index_path']))

    def test_reviewed_score_uses_the_original_execution_archive(self):
        self.add_step('step_1')
        record = dict(score_path='analysis/score-review/runs/example/score.json',
                      original_score_path=self.record['score_path'])
        self.assertEqual(build_tables.executed_nodes(record)[0], 1)

    def test_retries_of_same_step_count_once(self):
        self.add_step('step_1', attempt_count=3)
        count, sources = build_tables.executed_nodes(self.record)
        self.assertEqual(count, 1)
        self.assertEqual(sources[0]['started_attempts'], 3)

    def test_unstarted_pending_step_is_not_counted(self):
        self.add_step('step_1', attempt_count=0, status='pending')
        self.assertEqual(build_tables.executed_nodes(self.record)[0], 0)

    def test_attempt_without_start_is_not_counted(self):
        self.add_step('step_1', status='pending', started=False)
        self.assertEqual(build_tables.executed_nodes(self.record)[0], 0)

    def test_failed_started_step_is_counted(self):
        self.add_step('step_1', status='failed')
        self.assertEqual(build_tables.executed_nodes(self.record)[0], 1)

    def test_incomplete_index_is_rejected(self):
        self.add_step('step_1')
        self.write_json(self.session / 'steps_index.meta.json', dict(indexed_step_count=2))
        with self.assertRaises(ValueError):
            build_tables.executed_nodes(self.record)

    def test_inconsistent_attempt_identity_is_rejected(self):
        self.add_step('step_1')
        path = self.session / 'attempts/step_1_attempt_0/attempt.json'
        attempt = json.loads(path.read_text())
        attempt['step_id'] = 'other_step'
        self.write_json(path, attempt)
        with self.assertRaises(ValueError):
            build_tables.executed_nodes(self.record)


if __name__ == '__main__':
    unittest.main()
