import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import summarize_reruns as reruns


class RerunSummaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repository = self.root / 'evaluation'
        self.repository.mkdir()
        self.batch = self.repository / 'run_scripts/batches/new-effect'
        self.batch.mkdir(parents=True)
        self.config = self.root / 'experiment.json'
        self.settings = dict(experiment_id='new-experiment', case_ids=['first', 'second'],
                             repeat=2, modes=[dict(id='ariadne_traex'), dict(id='code_traex')],
                             trae_homes=[dict(home='/private/operator-home')])
        self.write(self.config, self.settings)
        self.write(self.batch / 'meta.json', dict(batch_id=self.batch.name,
                   experiment_id='new-experiment', private_token='not-for-output'))
        for case_id in self.settings['case_ids']:
            for mode in self.settings['modes']:
                for repeat in range(1, 3):
                    self.add_run(case_id, mode['id'], repeat)

    def write(self, filename, data):
        filename.parent.mkdir(parents=True, exist_ok=True)
        filename.write_text(json.dumps(data))

    def add_run(self, case_id, mode, repeat, total=100, complete=True):
        directory = self.batch / case_id / mode / f'repeat-{repeat}'
        identity = dict(case_id=case_id, mode=mode, repeat=repeat,
                        run_id=f'{self.batch.name}/{case_id}/{mode}/repeat-{repeat}')
        scores = dict(requirements=total / 4, stages=total / 2, order=total / 4,
                      max_requirements=25, max_stages=50, max_order=25,
                      total=total, normalized_total=total, max_total=100)
        score = dict(schema_version=6, run=identity, scores=scores,
                     metrics=dict(total_tokens=1000000, token_usage_complete=True,
                                  wall_time_seconds=3600),
                     deliveries=[dict(stages=[dict(id='cd', dimensions=[dict(
                         id='completion', verdict='passed' if complete else 'failed')])])])
        self.write(directory / 'evaluation/score.json', score)
        self.write(directory / 'collection/collected.json', dict(run=identity))
        self.write(directory / 'case_snapshot/evaluation/scoring.json', dict(version=6))
        return directory

    def summary(self, study='effect'):
        return reruns.summarize(self.repository, study, self.batch, self.config)

    def test_reads_new_batch_not_published_indexes(self):
        self.write(self.repository / 'analysis/evaluation-records/run-index.csv', {'stale': True})
        self.add_run('first', 'ariadne_traex', 1, total=80, complete=False)
        result = self.summary()
        self.assertEqual(result['expected_runs'], 8)
        self.assertEqual(result['rows'][0]['score'], 95)
        self.assertEqual(result['rows'][0]['cd_completion_rate'], 75)
        self.assertEqual(result['rows'][0]['tokens_m'], 1)
        self.assertEqual(result['rows'][0]['hours'], 1)
        self.assertNotIn('not-for-output', json.dumps(result))
        self.assertNotIn('/private/operator-home', json.dumps(result))
        self.assertTrue(all(not Path(row['score_path']).is_absolute() for row in result['records']))

    def test_case_average_gives_cases_equal_weight(self):
        rows = [dict(case_id='first', score=10), dict(case_id='first', score=10),
                dict(case_id='second', score=4)]
        self.assertEqual(reruns.case_average(rows, 'score'), 7)

    def test_missing_run_is_not_silently_dropped(self):
        (self.batch / 'first/code_traex/repeat-2/evaluation/score.json').unlink()
        with self.assertRaises(ValueError):
            self.summary()

    def test_invalid_final_completion_verdict_is_rejected(self):
        filename = self.batch / 'first/ariadne_traex/repeat-1/evaluation/score.json'
        score = json.loads(filename.read_text())
        score['deliveries'][0]['stages'][0]['dimensions'][0]['verdict'] = True
        self.write(filename, score)
        with self.assertRaises(ValueError):
            self.summary()

    def test_explicit_incompletion_counts_as_uncompleted(self):
        filename = self.batch / 'first/ariadne_traex/repeat-1/evaluation/score.json'
        score = json.loads(filename.read_text())
        score['deliveries'][0]['stages'][0]['dimensions'][0]['verdict'] = 'incomplete'
        self.write(filename, score)
        self.assertEqual(self.summary()['rows'][0]['cd_completion_rate'], 75)

    def test_mismatched_identity_is_rejected(self):
        filename = self.batch / 'first/ariadne_traex/repeat-1/evaluation/score.json'
        score = json.loads(filename.read_text())
        score['run']['repeat'] = 2
        self.write(filename, score)
        with self.assertRaises(ValueError):
            self.summary()

    def test_invalid_component_or_normalized_total_is_rejected(self):
        filename = self.batch / 'first/ariadne_traex/repeat-1/evaluation/score.json'
        original = json.loads(filename.read_text())
        for field, value in [('requirements', True), ('stages', 51), ('normalized_total', 99)]:
            with self.subTest(field=field):
                score = json.loads(json.dumps(original))
                score['scores'][field] = value
                self.write(filename, score)
                with self.assertRaises(ValueError):
                    self.summary()

    def test_incomplete_tokens_do_not_remove_scored_runs(self):
        filename = self.batch / 'first/ariadne_traex/repeat-1/evaluation/score.json'
        score = json.loads(filename.read_text())
        score['metrics']['token_usage_complete'] = False
        self.write(filename, score)
        row = self.summary()['rows'][0]
        self.assertEqual(row['score'], 100)
        self.assertEqual(row['runs'], 4)
        self.assertIsNone(row['tokens_m'])
        self.assertEqual(row['token_coverage'], 'incomplete')

    def test_config_duplicates_and_path_traversal_are_rejected(self):
        for cases in [['first', 'first'], ['../outside']]:
            with self.subTest(cases=cases):
                self.settings['case_ids'] = cases
                self.write(self.config, self.settings)
                with self.assertRaises(ValueError):
                    self.summary()

    def test_symlink_cannot_read_outside_batch(self):
        filename = self.batch / 'first/ariadne_traex/repeat-1/evaluation/score.json'
        outside = self.root / 'outside.json'
        outside.write_bytes(filename.read_bytes())
        filename.unlink()
        filename.symlink_to(outside)
        with self.assertRaises(ValueError):
            self.summary()

    def test_output_is_fresh_and_preserves_inputs(self):
        result = self.summary()
        before = {str(path): path.read_bytes() for path in self.batch.rglob('*') if path.is_file()}
        output = self.repository / 'reproduction-results/new-effect'
        reruns.write_summary(result, output, self.repository, self.batch)
        self.assertTrue((output / 'tables/quality.tex').is_file())
        self.assertTrue((output / 'tables/cost.tex').is_file())
        self.assertTrue((output / 'run-index.csv').is_file())
        self.assertEqual(len(json.loads((output / 'summary.json').read_text())['records']), 8)
        self.assertEqual(before, {str(path): path.read_bytes() for path in self.batch.rglob('*') if path.is_file()})
        with self.assertRaises(ValueError):
            reruns.write_summary(result, output, self.repository, self.batch)

    def test_output_cannot_overwrite_published_artifacts_or_input_batch(self):
        result = self.summary()
        for output in [self.repository / 'paper_artifacts/new', self.batch / 'summary', self.repository]:
            with self.subTest(output=output), self.assertRaises(ValueError):
                reruns.write_summary(result, output, self.repository, self.batch)

    def test_native_swe_scoring_and_elapsed_time(self):
        self.settings.update(case_ids=['first'], repeat=1, modes=[dict(id='ariadne_traex')])
        self.write(self.config, self.settings)
        directory = self.batch / 'first/ariadne_traex/repeat-1'
        identity = dict(case_id='first', mode='ariadne_traex', repeat=1,
                        started_at='2026-12-01T00:00:00+00:00', ended_at='2026-12-01T01:00:00+00:00')
        score = dict(schema_version='swebench.score/v1', run=identity,
                     metrics=dict(resolved=True, infra_failure=False,
                                  model_usage=dict(total_tokens=1200000, coverage='known_sessions')))
        self.write(directory / 'evaluation/score.json', score)
        self.write(directory / 'collection/collected.json', dict(run=identity))
        row = self.summary('swe')['rows'][0]
        self.assertEqual(row['resolved'], 1)
        self.assertEqual(row['resolved_rate'], 100)
        self.assertEqual(row['tokens_m'], 1.2)
        self.assertEqual(row['hours'], 1)
        self.assertEqual(row['token_coverage'], 'known_sessions')

    def test_ablation_counts_steps_not_attempts(self):
        self.settings.update(case_ids=['first'], repeat=1, modes=[dict(id='ariadne_full')])
        self.write(self.config, self.settings)
        directory = self.add_run('first', 'ariadne_full', 1)
        session = directory / 'evidences/ariadne/sessions/session_1'
        self.write(session / 'session.json', dict(session_id='session_1'))
        entries = [dict(step_id='step_1', node_ref='task/agent'), dict(step_id='step_2', node_ref='task/agent')]
        self.write(session / 'steps_index.meta.json', dict(indexed_step_count=2))
        (session / 'steps_index.jsonl').write_text(''.join(json.dumps(entry) + '\n' for entry in entries))
        for entry, attempts in zip(entries, [['attempt_1', 'attempt_2'], []]):
            self.write(session / 'steps' / (entry['step_id'] + '.json'),
                       dict(**entry, session_id='session_1', attempt_ids=attempts))
            for attempt_id in attempts:
                self.write(session / 'attempts' / attempt_id / 'attempt.json',
                           dict(attempt_id=attempt_id, step_id=entry['step_id'], session_id='session_1',
                                started_at='2026-12-01T00:00:00+00:00'))
        result = self.summary('ablation')
        self.assertEqual(result['rows'][0]['nodes'], 1)
        self.assertEqual(result['records'][0]['node_count_sources'][0]['started_attempts'], 2)
        self.assertEqual(len(result['records'][0]['node_count_sources'][0]['snapshot_hashes']), 4)

    def test_cli_runs_without_model_calls(self):
        output = self.root / 'cli-output'
        script = Path(reruns.__file__)
        process = subprocess.run([sys.executable, '-B', str(script), '--repository', str(self.repository),
            '--study', 'effect', '--batch', str(self.batch), '--config', str(self.config),
            '--output', str(output)], capture_output=True, text=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue((output / 'summary.json').is_file())


if __name__ == '__main__':
    unittest.main()
