"""Regression checks for isolation, missing tests and evidence integrity."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tarfile
import io
import unittest
import threading
import time
import tomllib
from contextlib import contextmanager, redirect_stdout
from unittest.mock import patch as mock_patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.common import ROOT, RUNTIME, BenchmarkError, lock, object_hash, sha256, write_json
from run_scripts import common
from run_scripts import state, status as status_script
from run_scripts.collector import collect as collector
from run_scripts.evaluator import evaluate as evaluator
from run_scripts.setup.audit import audit_batch
from run_scripts.official import constants, grade
from run_scripts.runner.isolate import command
from run_scripts.runner.run import jobs
from run_scripts.evaluator.evaluate import evaluate, aggregate, test_counts as required_test_counts
from run_scripts.runner import run as runner
from run_scripts.runner.task_prompt import TASK_INSTRUCTION, instruction_record
from run_scripts.setup import validate as validator
from run_scripts.runner.candidate import freeze
from run_scripts.log_normalization import django_aliases, pytest_status_aliases
from run_scripts.environment import clear_stale_cache_locks, source_archive, local_base, reset_test_files


class LocalTests(unittest.TestCase):
    def setUp(self):
        common.STOP.clear()
        (RUNTIME / 'test-tmp').mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=RUNTIME / 'test-tmp')
        self.root = Path(self.temp.name)

    def tearDown(self):
        common.STOP.clear()
        self.temp.cleanup()

    def finished_fixture(self, repeat, *, run_id='fixture-run', score=None):
        cid, mode, number = repeat.parents[1].name, repeat.parent.name, int(repeat.name.removeprefix('repeat-'))
        row = {'instance_id': cid, 'repo': 'pytest-dev/pytest', 'version': '7.2', 'base_commit': '0' * 40,
               'FAIL_TO_PASS': '["test_fix"]', 'PASS_TO_PASS': '["test_stable"]'}
        environment = {'log_parser': 'parse_log_pytest'}
        rules = {'total_points': 100, 'grading_revision': 'fixture', 'score_allocation': 'swebench_resolved',
                 'rounds': [{'requirements': [{'max_points': 100}]}]}
        patch = repeat / 'evidences/candidate.patch'
        patch.parent.mkdir(parents=True, exist_ok=True)
        patch.write_text('fixture candidate')
        candidate = {'path': str(patch.relative_to(ROOT)), 'sha256': sha256(patch)}
        identity = {'run_id': run_id, 'case_id': cid, 'mode': mode, 'repeat': number}
        result = {**identity, 'status': 'finished', 'phase': 'finished', 'candidate': candidate,
                  'source_sha256': object_hash(row), 'model': {'model': 'fixture'},
                  'started_at': '2026-01-01T00:00:00+00:00', 'ended_at': '2026-01-01T00:00:01+00:00',
                  'turn': {'session_id': 'fixture-session', 'status': 'success', 'exit_code': 0}}
        write_json(repeat / 'result.json', result)
        write_json(repeat / 'finished.json', {'run_id': run_id, 'status': 'finished'})
        (repeat / '.generation').write_text(run_id)
        write_json(repeat / 'evidences/commands/turn-01.command.json', {'exit_code': 0, 'ended_at': result['ended_at']})
        write_json(repeat / 'case_snapshot/evaluation/raw_case.json', row)
        write_json(repeat / 'case_snapshot/environment.json', environment)
        write_json(repeat / 'case_snapshot/evaluation/scoring.json', rules)
        (repeat / 'case_snapshot/evaluation/requirements.lock').write_text('')
        if score is not None:
            log = repeat / 'evidences/tests.log'
            fixed = 'PASSED' if score == 100 else 'FAILED'
            log.write_text(constants.START_TEST_OUTPUT + f'\n{fixed} test_fix\nPASSED test_stable\n' + constants.END_TEST_OUTPUT + '\n' + constants.TEST_EXIT_CODE + (' 0\n' if score == 100 else ' 1\n'))
            actual = grade(row, environment, patch.read_text(), log)
            signature = object_hash({'run': run_id, 'candidate': candidate['sha256'], 'row': row,
                                     'environment': environment, 'rules': rules})
            facts = {'run': {**identity, 'runner_status': 'finished', 'started_at': result['started_at'], 'ended_at': result['ended_at'], 'backend': 'local'},
                     'candidate': candidate, 'input_signature': signature, 'model_usage': {},
                     'tests': {'candidate_applied': True, **actual, 'log': {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}},
                     'evidences': [{'path': str(patch.relative_to(ROOT)), 'sha256': sha256(patch)},
                                   {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}]}
            collected = repeat / 'collection/collected.json'
            write_json(collected, facts)
            write_json(collected.with_name('success.json'), {'run_id': run_id, 'input_signature': signature, 'sha256': sha256(collected)})
            scored = repeat / 'evaluation/score.json'
            write_json(scored, {'run': facts['run'], 'score': score, 'metrics': {'resolved': actual['official_report']['resolved'], 'infra_failure': False},
                               'official_report': actual['official_report']})
            write_json(scored.with_name('success.json'), {'run_id': run_id, 'sha256': sha256(scored),
                       'input_signature': object_hash({'collection': sha256(collected), 'rules': rules})})
        return result

    def experiment_fixture(self, batch, **updates):
        config = {'experiment_id': 'fixture', 'batch_id': str(batch), 'case_ids': ['fixture__repo-1'],
                  'repeat': 1, 'modes': ['native_traex'], 'validate': False, 'postprocess': False,
                  'trae_homes': [{'id': 'fixture', 'home': str(self.root / 'home'), 'concurrency': 1}],
                  'model': 'fixture', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        config.update(updates)
        path = self.root / (batch.name + '-experiment.json')
        write_json(path, config)
        return path, config

    def fake_job(self, batch, job, config, *, control=None, **kwargs):
        result = self.finished_fixture(batch / job['key'], run_id=control.run_id if control else 'fixture-run')
        if control:
            control.bind(result['run_id'])
        return {'key': job['key'], 'status': 'finished', 'run_id': result['run_id']}

    @contextmanager
    def local_runner(self):
        inputs = self.root / 'private-inputs'
        cid = 'fixture__repo-1'
        row = {'instance_id': cid, 'repo': 'pytest-dev/pytest', 'base_commit': '0' * 40}
        write_json(inputs / 'cases' / (cid + '.json'), row)
        definition = inputs / 'benchmark_cases' / cid
        write_json(definition / 'environment.json', {'test_command': ['python', '-c', 'pass']})
        write_json(definition / 'evaluation/scoring.json', {'total_points': 100})
        (definition / 'task.md').write_text('Update main.py in this isolated test repository.')
        (inputs / 'requirements.lock').write_text('')
        def prepare_stub(row, environment, workspace, prefix, evidence, **kwargs):
            common.check_cancel(kwargs.get('cancel_check'))
            workspace.mkdir(parents=True)
            env = common.base_env(self.root / 'git-tmp')
            for argv in [['git', 'init', '-q'], ['git', 'config', 'user.name', 'Benchmark Fixture'],
                         ['git', 'config', 'user.email', 'fixture@example.invalid']]:
                subprocess.run(argv, cwd=workspace, env=env, check=True, capture_output=True)
            (workspace / '.git/info/exclude').write_text('.ariadne/\n.swe-bench/\n')
            (workspace / 'main.py').write_text('before\n')
            subprocess.run(['git', 'add', 'main.py'], cwd=workspace, env=env, check=True, capture_output=True)
            subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '--no-gpg-sign', '-qm', 'baseline'], cwd=workspace, env=env, check=True, capture_output=True)
            common.check_cancel(kwargs.get('cancel_check'))
        def home_stub(runtime, prefix, model, auth_home, **kwargs):
            return common.base_env(runtime / 'tmp'), {'model': 'fixture', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        with mock_patch.object(runner, 'ROOT', inputs), \
                mock_patch.object(runner, 'valid_record', return_value={'requirements_freeze': 'requirements.lock'}), \
                mock_patch.object(runner, 'prepare', side_effect=prepare_stub), \
                mock_patch.object(runner, 'local_base', side_effect=lambda workspace, row: subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=workspace, text=True).strip()), \
                mock_patch.object(runner, 'model_home', side_effect=home_stub):
            yield

    def execute_stub(self, mode, task, workspace, runtime, call, **kwargs):
        record = call([sys.executable, '-B', '-c', 'from pathlib import Path; Path("main.py").write_text("after\\n")'], 'turn-01')
        return {'session_id': 'fixture-session', 'status': 'success', 'exit_code': record['exit_code'], 'ended_at': record['ended_at']}

    def wait_pid(self, path):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if path.is_file() and path.read_text().strip().isdigit():
                return int(path.read_text())
            threading.Event().wait(0.01)
        raise AssertionError('Fixture subprocess did not report its PID')

    def detached_command(self, pid_file):
        code = ('import subprocess,sys,time; from pathlib import Path; '
                'child=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"],start_new_session=True); '
                f'Path({str(pid_file)!r}).write_text(str(child.pid)); time.sleep(60)')
        return [sys.executable, '-B', '-c', code]

    def test_private_namespace_hides_dataset_and_preserves_allowed_writes(self):
        workspace = self.root / 'workspace'
        runtime = self.root / 'runtime'
        workspace.mkdir()
        runtime.mkdir()
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        dataset = ROOT / manifest['files']['jsonl']['path']
        self.assertTrue(dataset.is_file())
        code = ('from pathlib import Path; '
                f'assert not Path({str(dataset)!r}).exists(); '
                f'assert not Path({str(ROOT.parent / "README.md")!r}).exists(); '
                f'Path({str(workspace / "allowed.txt")!r}).write_text("ok"); '
                'Path("/tmp/private.txt").write_text("private")')
        subprocess.run(command([sys.executable, '-c', code], workspace, [workspace, runtime]), check=True)
        self.assertEqual((workspace / 'allowed.txt').read_text(), 'ok')
        self.assertEqual((runtime / 'sandbox-tmp/private.txt').read_text(), 'private')

    def test_missing_required_test_cannot_resolve(self):
        row = {'instance_id': 'fixture__repo-1', 'repo': 'pytest-dev/pytest', 'version': '7.2',
               'FAIL_TO_PASS': '["test_fix"]', 'PASS_TO_PASS': '["test_stable"]'}
        path = self.root / 'tests.log'
        path.write_text(constants.START_TEST_OUTPUT + '\nPASSED test_stable\n' + constants.END_TEST_OUTPUT + '\n' + constants.TEST_EXIT_CODE + ' 0\n')
        report = grade(row, {'log_parser': 'parse_log_pytest'}, 'nonempty patch', path)
        self.assertFalse(report['official_report']['resolved'])
        counts = required_test_counts(['test_fix'], report['official_report']['tests_status']['FAIL_TO_PASS'], report['status_map'])
        self.assertEqual(counts, {'passed': 0, 'failed': 0, 'required': 1, 'unknown': 1})

    def test_runner_returns_failure_when_postprocessing_fails(self):
        batch = self.root / 'postprocess-batch'
        config = {'experiment_id': 'fixture', 'case_ids': ['fixture__repo-1'],
                  'repeat': 1, 'modes': ['native_traex'], 'batch_id': str(batch),
                  'postprocess': True, 'collection_concurrency': 1,
                  'validate': False,
                  'trae_homes': [{'id': 'fixture', 'concurrency': 1}],
                  'model': 'fixture', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        experiment = self.root / 'experiment.json'
        write_json(experiment, config)
        self.finished_fixture(batch / 'fixture__repo-1/native_traex/repeat-1')
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                mock_patch.object(runner, 'model_defaults', side_effect=AssertionError('complete config should not load global defaults')), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch('run_scripts.collector.collect.collect_batch', return_value=[{'status': 'failed'}]) as collector, \
                mock_patch('run_scripts.evaluator.evaluate.evaluate_batch', return_value=[]):
            self.assertEqual(runner.main(), 1)
            collector.assert_called_once_with(batch, concurrency=1)
        metadata = json.loads((batch / 'meta.json').read_text())
        self.assertEqual(metadata['postprocess']['collection_failed'], 1)

    def test_resume_preserves_batch_model_when_global_defaults_change(self):
        batch = self.root / 'fixed-model-batch'
        previous = {'model': 'fixture-old', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'experiment': previous})
        with mock_patch.object(runner, 'model_defaults', return_value={**previous, 'model': 'fixture-new'}):
            self.assertEqual(runner.resolve_model_settings({}, batch), previous)
            runner.model_defaults.assert_not_called()
            with self.assertRaisesRegex(BenchmarkError, 'is fixed'):
                runner.resolve_model_settings({}, batch, 'fixture-new')

    def test_single_experiment_directory_reads_all_execution_settings(self):
        batch = self.root / 'planned-batch'
        config = {'experiment_id': 'fixture', 'batch_id': str(batch), 'case_ids': ['a', 'b'],
                  'repeat': 2, 'modes': ['ariadne_traex', 'native_traex'],
                  'dry_run': True, 'validate': True, 'postprocess': True, 'force': False,
                  'collection_concurrency': 1, 'trae_homes': [{'id': 'fixture', 'concurrency': 3}],
                  'model': 'fixture', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        write_json(self.root / 'experiment.json', config)
        output = io.StringIO()
        with mock_patch.object(sys, 'argv', ['run.py', str(self.root)]), \
                mock_patch.object(runner, 'model_defaults', side_effect=AssertionError('global config should not be read')), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'validate', side_effect=AssertionError('dry run should not rebuild validation')), \
                mock_patch.object(runner, 'run_job', side_effect=AssertionError('dry run should not call a model')), \
                mock_patch.object(runner, 'write_json', side_effect=AssertionError('dry run should not write a batch')), \
                redirect_stdout(output):
            self.assertEqual(runner.main(), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan['batch_id'], str(batch))
        self.assertEqual(plan['planned_runs'], 8)
        self.assertEqual(plan['execution_settings']['home_concurrency'], 3)
        self.assertEqual(plan['execution_settings']['collection_concurrency'], 1)
        self.assertTrue(plan['execution_settings']['validate'])
        self.assertTrue(plan['execution_settings']['postprocess'])
        self.assertFalse(batch.exists())

    def test_common_experiment_schema_applies_automatic_run_defaults(self):
        batch = self.root / 'common-schema-batch'
        config = {'experiment_id': str(batch), 'description': 'common schema fixture',
                  'case_ids': ['a', 'b'], 'repeat': 2, 'git_baseline': True,
                  'modes': [{'id': 'ariadne_traex'}, {'id': 'native_traex'}],
                  'trae_homes': [{'id': 'one', 'home': str(self.root / 'one'), 'concurrency': 4},
                                 {'id': 'two', 'home': str(self.root / 'two'), 'concurrency': 4}]}
        experiment = self.root / 'experiment.json'
        write_json(experiment, config)
        output = io.StringIO()
        shared = {'model': 'shared-model', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment), '--dry-run']), \
                mock_patch.object(runner, 'model_defaults', return_value=shared) as defaults, \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'validate', side_effect=AssertionError('preview should not rebuild validation')), \
                mock_patch.object(runner, 'write_json', side_effect=AssertionError('preview should not create a batch')), \
                redirect_stdout(output):
            self.assertEqual(runner.main(), 0)
        defaults.assert_called_once_with()
        plan = json.loads(output.getvalue())
        self.assertEqual(plan['batch_id'], str(batch))
        self.assertEqual(plan['planned_runs'], 8)
        self.assertEqual(plan['execution_settings']['home_concurrency'], 8)
        self.assertTrue(plan['execution_settings']['validate'])
        self.assertTrue(plan['execution_settings']['postprocess'])
        self.assertFalse(plan['execution_settings']['force'])
        self.assertEqual(plan['execution_settings']['model'], shared['model'])
        self.assertEqual(set(plan['execution_settings']['trae_homes'][0]), {'id', 'home', 'concurrency', 'disabled'})
        self.assertEqual(json.loads(experiment.read_text()), config)
        self.assertFalse(batch.exists())

    def test_all_batch_input_forms_resolve_to_the_same_directory(self):
        batch_id = 'input-fixture'
        batch = self.root / 'run_scripts/batches' / batch_id
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'batch_id': batch_id})
        directory = self.root / 'experiment'
        config = directory / 'experiment.json'
        write_json(config, {'experiment_id': batch_id, 'case_ids': ['a']})
        with mock_patch.object(common, 'ROOT', self.root):
            for value in [config, directory, batch_id, batch, Path('run_scripts/batches') / batch_id]:
                with self.subTest(value=value):
                    self.assertEqual(common.batch_path(value), batch)
                    self.assertEqual(common.read_batch_meta(value)['batch_id'], batch_id)
            legacy = self.root / 'legacy.json'
            write_json(legacy, {'experiment_id': 'old-experiment', 'batch_id': str(batch), 'case_ids': ['a']})
            self.assertEqual(common.batch_path(legacy), batch)

    def test_missing_batch_postprocessing_fails_without_creating_output(self):
        config = self.root / 'experiment.json'
        write_json(config, {'experiment_id': 'missing-batch', 'case_ids': ['a']})
        with mock_patch.object(common, 'ROOT', self.root):
            for call in [collector.collect_batch, evaluator.evaluate_batch]:
                with self.subTest(call=call.__name__), self.assertRaisesRegex(BenchmarkError, 'run the experiment first'):
                    call(config)
            self.assertFalse((self.root / 'run_scripts/batches/missing-batch').exists())

    def test_batch_audit_uses_frozen_repeat_plan_and_accepts_zero_score(self):
        batch = self.root / 'generic-audit-batch'
        cid, mode = 'fixture__repo-1', 'native_traex'
        cfg = {'experiment_id': str(batch), 'case_ids': [cid], 'repeat': 2, 'modes': [mode]}
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'batch_id': 'generic-fixture',
                   'status': 'finished', 'experiment': cfg})
        row = {'instance_id': cid, 'repo': 'pytest-dev/pytest', 'version': '7.2',
               'FAIL_TO_PASS': '["test_fix"]', 'PASS_TO_PASS': '["test_stable"]'}
        environment, rules = {'log_parser': 'parse_log_pytest'}, {'total_points': 100}
        for number in (1, 2):
            repeat = batch / cid / mode / f'repeat-{number}'
            patch = repeat / 'evidences/candidate.patch'
            patch.parent.mkdir(parents=True)
            patch.write_text('fixture candidate')
            candidate = {'path': str(patch.relative_to(ROOT)), 'sha256': sha256(patch)}
            identity = {'run_id': f'run-{number}', 'case_id': cid, 'mode': mode, 'repeat': number}
            write_json(repeat / 'result.json', {**identity, 'status': 'finished', 'candidate': candidate,
                       'source_sha256': object_hash(row), 'model': {'model': 'fixture'},
                       'turn': {'session_id': f'session-{number}', 'exit_code': 0}})
            write_json(repeat / 'finished.json', {'run_id': identity['run_id']})
            write_json(repeat / 'case_snapshot/evaluation/raw_case.json', row)
            write_json(repeat / 'case_snapshot/environment.json', environment)
            write_json(repeat / 'case_snapshot/evaluation/scoring.json', rules)
            log = repeat / 'evidences/tests.log'
            status = 'FAILED' if number == 1 else 'PASSED'
            log.write_text(constants.START_TEST_OUTPUT + f'\n{status} test_fix\nPASSED test_stable\n' + constants.END_TEST_OUTPUT + '\n' + constants.TEST_EXIT_CODE + (' 1\n' if number == 1 else ' 0\n'))
            actual = grade(row, environment, patch.read_text(), log)
            signature = object_hash({'run': identity['run_id'], 'candidate': candidate['sha256'],
                                     'row': row, 'environment': environment, 'rules': rules})
            facts = {'run': identity, 'candidate': candidate, 'input_signature': signature,
                     'tests': {'candidate_applied': True, **actual, 'log': {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}},
                     'evidences': [{'path': str(patch.relative_to(ROOT)), 'sha256': sha256(patch)},
                                   {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}]}
            collected = repeat / 'collection/collected.json'
            write_json(collected, facts)
            write_json(collected.with_name('success.json'), {'run_id': identity['run_id'], 'input_signature': signature, 'sha256': sha256(collected)})
            score = repeat / 'evaluation/score.json'
            write_json(score, {'run': identity, 'score': 0 if number == 1 else 100, 'official_report': actual['official_report']})
            write_json(score.with_name('success.json'), {'run_id': identity['run_id'], 'sha256': sha256(score),
                       'input_signature': object_hash({'collection': sha256(collected), 'rules': rules})})
        config_file = self.root / 'audit-experiment.json'
        write_json(config_file, {**cfg, 'repeat': 3})
        result = audit_batch(config_file)
        self.assertEqual(result['benchmark_runs'], 2)
        self.assertEqual(result['repeat'], 2)
        self.assertEqual([row['score'] for row in result['runs']], [0, 100])
        self.assertEqual(result['infra_failures'], 0)

    def test_legacy_cli_overrides_config_without_mutating_files(self):
        batch = self.root / 'cli-batch'
        batch.mkdir()
        sentinel = batch / 'keep.txt'
        sentinel.write_text('keep')
        config = {'experiment_id': 'fixture', 'batch_id': str(self.root / 'config-batch'),
                  'case_ids': ['a', 'b'], 'repeat': 1, 'modes': ['ariadne_traex', 'native_traex'],
                  'dry_run': False, 'validate': False, 'postprocess': False, 'force': False,
                  'trae_homes': [{'id': 'fixture', 'concurrency': 3}],
                  'model': 'fixture-old', 'model_provider': 'trae',
                  'model_reasoning_effort': 'high'}
        experiment = self.root / 'experiment.json'
        write_json(experiment, config)
        output = io.StringIO()
        argv = ['run.py', str(experiment), str(batch), '--dry-run', '--validate', '--postprocess',
                '--force', '--model', 'fixture-new', '--case', 'b', '--mode', 'native_traex']
        with mock_patch.object(sys, 'argv', argv), \
                mock_patch.object(runner, 'model_defaults', side_effect=AssertionError('explicit settings should be used')), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'write_json', side_effect=AssertionError('preview should not overwrite files')), \
                redirect_stdout(output):
            self.assertEqual(runner.main(), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan['batch_id'], str(batch))
        self.assertEqual(plan['planned_runs'], 1)
        self.assertEqual(plan['runs'][0]['case_id'], 'b')
        self.assertEqual(plan['runs'][0]['mode']['id'], 'native_traex')
        self.assertEqual(plan['execution_settings']['model'], 'fixture-new')
        self.assertEqual(plan['execution_settings']['home_concurrency'], 3)
        self.assertTrue(plan['execution_settings']['force'])
        self.assertEqual(json.loads(experiment.read_text()), config)
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_invalid_execution_config_is_rejected_before_batch_creation(self):
        batch = self.root / 'invalid-batch'
        original = {'experiment_id': 'fixture', 'batch_id': str(batch), 'case_ids': ['a'],
                    'repeat': 1, 'modes': ['native_traex'], 'trae_homes': [{'id': 'fixture', 'concurrency': 1}]}
        for field, value in [('force', 'false'), ('repeat', 0), ('collection_concurrency', -1),
                             ('trae_homes', []), ('trae_homes', [{'id': 'x', 'concurrency': 0}]),
                             ('trae_homes', [{'id': 'x', 'concurrency': True}]),
                             ('trae_homes', [{'id': 'x', 'concurrency': 1, 'disabled': True}]),
                             ('case_ids', ['a', 'a']), ('modes', [{'id': []}]), ('model', ''), ('git_baseline', False)]:
            with self.subTest(field=field):
                experiment = self.root / 'experiment.json'
                write_json(experiment, {**original, field: value})
                with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                        mock_patch.object(runner, 'model_defaults', return_value={'model': 'fixture', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}), \
                        mock_patch.object(runner, 'write_json', side_effect=AssertionError('invalid config should not write output')):
                    with self.assertRaises(BenchmarkError):
                        runner.main()
                self.assertFalse(batch.exists())

    def test_home_pool_normalizes_legacy_paths_and_rejects_duplicates(self):
        source = str(self.root / 'home-one')
        result = runner.resolve_home_pool([{'id': 'one', 'home': source, 'concurrency': 4}])
        self.assertEqual(result[0]['home'], source)
        self.assertFalse(result[0]['disabled'])
        legacy = runner.resolve_home_pool([{'id': 'old', 'auth_home': source, 'concurrency': 4}])
        self.assertEqual(legacy[0]['home'], source)
        self.assertNotIn('auth_home', legacy[0])
        for entries in [
            [{'id': 'x', 'concurrency': 1}, {'id': 'x', 'concurrency': 1}],
            [{'id': 'x', 'auth_home': source, 'concurrency': 4}, {'id': 'y', 'auth_home': source, 'concurrency': 4}],
            [{'id': 'x', 'auth_home': 'relative-home', 'concurrency': 4}],
        ]:
            with self.subTest(entries=entries), self.assertRaises(BenchmarkError):
                runner.resolve_home_pool(entries)

    def test_canonical_home_creates_private_cli_configuration(self):
        source = self.root / 'login-home'
        source.mkdir()
        auth = source / 'auth.json'
        auth.write_text('{"fixture":"credential-source"}')
        original = sha256(auth)
        home = runner.resolve_home_pool([{'id': 'one', 'home': str(source), 'concurrency': 4}])[0]
        runtime = self.root / 'private-runtime'
        settings = {'model': 'fixture-model', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        env, selected = runner.model_home(runtime, runtime / 'env', auth_home=home['home'], settings=settings)
        self.assertEqual((runtime / 'trae/cli/auth.json').read_text(), auth.read_text())
        self.assertEqual(sha256(auth), original)
        self.assertEqual(env['TRAECLI_HOME'], str(runtime / 'trae/cli'))
        self.assertEqual(env['ARIADNE_HOME'], str(runtime / 'ariadne'))
        self.assertEqual(selected['model'], 'fixture-model')
        self.assertIn('model = "fixture-model"', (runtime / 'trae/traecli.toml').read_text())
        private = tomllib.loads((runtime / 'trae/traecli.toml').read_text())
        self.assertEqual(private['resource_dirs'], [])
        self.assertFalse(private['features']['plugins'])
        self.assertFalse(private['features']['hooks'])
        self.assertFalse(private['features']['skill_mcp_dependency_install'])
        self.assertFalse(private['skills']['bundled']['enabled'])
        self.assertFalse((runtime / 'trae/skills').exists())
        self.assertFalse((runtime / 'trae/plugins').exists())

    def test_scheduler_fills_home_slots_without_global_or_cpu_limits(self):
        batch = self.root / 'home-only-batch'
        homes = [{'id': 'one', 'auth_home': str(self.root / 'one'), 'concurrency': 4},
                 {'id': 'two', 'auth_home': str(self.root / 'two'), 'concurrency': 4}]
        config = {'experiment_id': 'fixture', 'batch_id': str(batch),
                  'case_ids': ['a', 'b', 'c', 'd'], 'repeat': 2,
                  'modes': ['ariadne_traex', 'native_traex'], 'trae_homes': homes,
                  'max_concurrency': 1, 'max_cpu_load': 0,
                  'validate': False, 'postprocess': False,
                  'model': 'fixture', 'model_provider': 'trae', 'model_reasoning_effort': 'high'}
        experiment = self.root / 'experiment.json'
        write_json(experiment, config)
        barrier = threading.Barrier(8)
        guard = threading.Lock()
        current, peaks, seen = {'one': 0, 'two': 0}, {'one': 0, 'two': 0, 'total': 0}, []
        def fake_job(batch, job, config, *, force=False, model=None, home=None, control=None):
            hid = home['id']
            with guard:
                current[hid] += 1
                peaks[hid] = max(peaks[hid], current[hid])
                peaks['total'] = max(peaks['total'], sum(current.values()))
                seen.append(job['key'])
            barrier.wait(timeout=5)
            self.finished_fixture(batch / job['key'], run_id=control.run_id)
            control.bind()
            with guard:
                current[hid] -= 1
            return {'key': job['key'], 'status': 'finished'}
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'run_job', side_effect=fake_job), \
                mock_patch.object(runner.os, 'getloadavg', side_effect=AssertionError('CPU must not gate launches')), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 0)
        self.assertEqual(peaks, {'one': 4, 'two': 4, 'total': 8})
        self.assertEqual(len(set(seen)), 16)
        saved = json.loads((batch / 'meta.json').read_text())['experiment']
        self.assertEqual(saved['home_concurrency'], 8)
        self.assertNotIn('max_concurrency', saved)
        self.assertNotIn('max_cpu_load', saved)

    def test_private_validation_cache_does_not_require_published_case_inputs(self):
        cid = 'fixture__private-987654321'
        row = {'instance_id': cid, 'repo': 'pytest-dev/pytest', 'version': '7.2',
               'FAIL_TO_PASS': '["test_fix"]', 'PASS_TO_PASS': '["test_stable"]'}
        environment = {'log_parser': 'parse_log_pytest'}
        private_runtime = self.root / 'private-runtime'
        target = private_runtime / 'validation' / cid
        result = {'status': 'passed', 'input_signature': validator.input_signature(row, environment)}
        for phase, status in [('baseline', 'FAILED'), ('gold', 'PASSED')]:
            log = target / (phase + '.log')
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(constants.START_TEST_OUTPUT + f'\n{status} test_fix\nPASSED test_stable\n' + constants.END_TEST_OUTPUT + '\n')
            result[phase + '_log'] = {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}
        write_json(target / 'result.json', result)
        self.assertFalse((ROOT / 'cases' / (cid + '.json')).exists())
        with mock_patch.object(validator, 'RUNTIME', private_runtime):
            self.assertEqual(validator.validate(cid, row=row, environment=environment), result)
            with self.assertRaisesRegex(BenchmarkError, 'does not match'):
                validator.valid_record('fixture__other-1', row=row, environment=environment)
        self.assertFalse((ROOT / 'cases' / (cid + '.json')).exists())

    def test_aggregate_excludes_score_with_changed_original_evidence(self):
        batch = self.root / 'aggregate-batch'
        repeat = batch / 'fixture__repo-1/native_traex/repeat-1'
        write_json(batch / 'meta.json', {'batch_id': 'fixture', 'experiment': {
            'case_ids': ['fixture__repo-1'], 'repeat': 1, 'modes': ['native_traex']}})
        self.finished_fixture(repeat, run_id='one', score=100)
        original = repeat / 'evidences/tests.log'
        self.assertEqual(aggregate(batch)['modes']['native_traex']['coverage'], 1)
        original.write_text('changed output')
        summary = aggregate(batch)['modes']['native_traex']
        self.assertEqual(summary['coverage'], 0)
        self.assertIsNone(summary['resolved_rate'])

    def test_django_multiline_results_keep_description_and_stable_identifier(self):
        raw = 'test_real (tests.RealCase)\nThe actual description. ... ok\ntest_missing (tests.RealCase)\n'
        normalized, aliases = django_aliases(raw)
        self.assertIn('The actual description. ... ok', normalized)
        self.assertIn('test_real (tests.RealCase) ... ok', normalized)
        self.assertNotIn('test_missing (tests.RealCase) ... ok', normalized)
        self.assertEqual(aliases[0]['header_line'], 1)
        self.assertEqual(aliases[0]['result_line'], 2)

    def test_django_python311_identifier_retains_legacy_dataset_name(self):
        raw = 'test_real (tests.RealCase.test_real) ... ok\n'
        normalized, aliases = django_aliases(raw)
        self.assertIn(raw.strip(), normalized)
        self.assertIn('test_real (tests.RealCase) ... ok', normalized)
        self.assertEqual(aliases[0]['result_line'], 1)

    def test_pytest_skip_alias_is_bound_to_observed_test_identity(self):
        raw = 'tests/test_plot.py::test_pdf SKIPPED (No PDF renderer)\ntests/test_plot.py::test_fix PASSED\n'
        normalized, aliases = pytest_status_aliases(raw)
        self.assertIn('SKIPPED tests/test_plot.py::test_pdf', normalized)
        self.assertIn('PASSED tests/test_plot.py::test_fix', normalized)
        self.assertEqual(aliases[0]['result_line'], 1)
        self.assertEqual(aliases[1]['result_line'], 2)

    def test_official_full_resolution_and_regression(self):
        row = {'instance_id': 'fixture__repo-1', 'repo': 'pytest-dev/pytest', 'version': '7.2',
               'FAIL_TO_PASS': '["test_fix"]', 'PASS_TO_PASS': '["test_stable"]'}
        path = self.root / 'tests.log'
        for regression, expected in [('PASSED', True), ('FAILED', False)]:
            path.write_text(constants.START_TEST_OUTPUT + f'\nPASSED test_fix\n{regression} test_stable\n' + constants.END_TEST_OUTPUT + '\n' + constants.TEST_EXIT_CODE + (' 0\n' if expected else ' 1\n'))
            report = grade(row, {'log_parser': 'parse_log_pytest'}, 'nonempty patch', path)
            self.assertEqual(report['official_report']['resolved'], expected)

    def test_same_run_lock_excludes_a_second_stage(self):
        with lock(self.root / 'run.lock'):
            with self.assertRaises(BenchmarkError):
                with lock(self.root / 'run.lock'):
                    self.fail('A second stage obtained the same lock')
            with lock(self.root / 'other.lock'):
                pass

    def test_cache_lock_recovery_refuses_a_live_git_writer(self):
        cache = self.root / 'cache'
        subprocess.run(['git', 'init', '--bare', '-q', str(cache)], check=True)
        stale = cache / 'shallow.lock'
        stale.write_text('stale')
        evidence = self.root / 'cache-evidence'
        process = subprocess.Popen(['git', '--git-dir', str(cache), 'hash-object', '--stdin'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            with lock(cache.with_suffix('.lock')):
                with self.assertRaisesRegex(BenchmarkError, 'live Git'):
                    clear_stale_cache_locks(cache, evidence)
                self.assertTrue(stale.exists())
        finally:
            process.communicate(b'data')
        with lock(cache.with_suffix('.lock')):
            clear_stale_cache_locks(cache, evidence)
        self.assertFalse(stale.exists())

    def test_commit_archive_keeps_original_reference_and_local_git_baseline_separate(self):
        archive = RUNTIME / 'source-archives/fixture__repo-987654321.tar.gz'
        archive.parent.mkdir(parents=True, exist_ok=True)
        try:
            with tarfile.open(archive, 'w:gz') as stream:
                for name, value in [('root/test_real.py', b'original\n'), ('root/.gitignore', b'*.data\n'),
                                    ('root/tracked.data', b'tracked despite ignore\n')]:
                    member = tarfile.TarInfo(name)
                    member.size = len(value)
                    stream.addfile(member, io.BytesIO(value))
            row = {'instance_id': 'fixture__repo-987654321', 'repo': 'fixture/repo',
                   'base_commit': 'a' * 40, 'created_at': '2024-01-01T00:00:00Z'}
            workspace = self.root / 'archive-workspace'
            source_archive(row, workspace, self.root / 'archive-evidence')
            metadata = json.loads((workspace / '.git/swebench-source.json').read_text())
            self.assertEqual(metadata['source_commit'], row['base_commit'])
            self.assertNotEqual(metadata['local_base_commit'], row['base_commit'])
            self.assertEqual(local_base(workspace, row), metadata['local_base_commit'])
            tracked = subprocess.check_output(['git', 'ls-files'], cwd=workspace, text=True)
            self.assertIn('tracked.data', tracked)
        finally:
            archive.unlink(missing_ok=True)
            archive.with_suffix('.json').unlink(missing_ok=True)
            archive.with_suffix('.lock').unlink(missing_ok=True)

    def test_scheduler_preserves_case_repeat_mode_order(self):
        rows = list(jobs({'case_ids': ['a', 'b'], 'repeat': 2,
                          'modes': ['ariadne_traex', 'native_traex']}))
        self.assertEqual([row['key'] for row in rows[:4]], ['a/ariadne_traex/repeat-1', 'a/native_traex/repeat-1',
                                                           'a/ariadne_traex/repeat-2', 'a/native_traex/repeat-2'])

    def test_scoring_rejects_tampered_candidate(self):
        batch = self.root / 'batch'
        repeat = batch / 'fixture__repo-1/native_traex/repeat-1'
        patch = repeat / 'evidences/candidate.patch'
        patch.parent.mkdir(parents=True)
        patch.write_text('original')
        facts = {'run': {'run_id': 'one'}, 'evidences': [{'path': str(patch.relative_to(ROOT)), 'sha256': sha256(patch)}]}
        write_json(repeat / 'result.json', {'run_id': 'one'})
        write_json(repeat / 'collection/collected.json', facts)
        write_json(repeat / 'collection/success.json', {'run_id': 'one', 'sha256': sha256(repeat / 'collection/collected.json')})
        patch.write_text('tampered')
        with self.assertRaisesRegex(BenchmarkError, 'Evidence changed'):
            evaluate(repeat)

    def test_freeze_includes_new_source_and_excludes_ignored_framework_files(self):
        repeat = self.root / 'freeze-run'
        workspace = repeat / 'workspace'
        workspace.mkdir(parents=True)
        subprocess.run(['git', 'init', '-q'], cwd=workspace, check=True)
        subprocess.run(['git', 'config', 'user.name', 'Local Benchmark Test'], cwd=workspace, check=True)
        subprocess.run(['git', 'config', 'user.email', 'benchmark@example.invalid'], cwd=workspace, check=True)
        (workspace / '.git/info/exclude').write_text('.ariadne/\n.swe-bench/\n')
        (workspace / 'main.py').write_text('before\n')
        subprocess.run(['git', 'add', 'main.py'], cwd=workspace, check=True)
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'baseline'], cwd=workspace, check=True)
        base = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=workspace, text=True).strip()
        (workspace / 'main.py').write_text('after\n')
        (workspace / 'new_source.py').write_text('new source\n')
        for name in ['.ariadne', '.swe-bench']:
            (workspace / name).mkdir()
            (workspace / name / 'private.txt').write_text('private\n')
        (repeat / 'evidences').mkdir()
        candidate = freeze(repeat, {'base_commit': base, 'run_id': 'unit-freeze'})
        patch = (ROOT / candidate['path']).read_text()
        self.assertIn('main.py', patch)
        self.assertIn('new_source.py', patch)
        self.assertNotIn('.ariadne', patch)
        self.assertNotIn('.swe-bench', patch)

    def test_resume_rebuilds_missing_result_or_candidate(self):
        for missing in ('result.json', 'evidences/candidate.patch'):
            with self.subTest(missing=missing):
                batch = self.root / missing.replace('/', '-')
                experiment, config = self.experiment_fixture(batch)
                job = next(jobs(config))
                self.finished_fixture(batch / job['key'])
                (batch / job['key'] / missing).unlink()
                with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                        mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                        mock_patch.object(runner, 'run_job', side_effect=self.fake_job) as model, redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 0)
                self.assertEqual(model.call_count, 1)
                self.assertIsNone(state.finish_problem(batch / job['key']))

    def test_resume_rejects_changed_plan_without_overwriting_batch(self):
        batch = self.root / 'fixed-plan'
        experiment, config = self.experiment_fixture(batch, case_ids=['a', 'b'], repeat=2,
                                                     modes=['ariadne_traex', 'native_traex'])
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'status': 'finished', 'experiment': config})
        original = (batch / 'meta.json').read_bytes()
        for field, value in [('case_ids', ['a']), ('repeat', 1), ('modes', ['native_traex'])]:
            with self.subTest(field=field):
                write_json(experiment, {**config, field: value})
                with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                        mock_patch.object(runner, 'validate', side_effect=AssertionError('changed plan must fail before validation')):
                    with self.assertRaisesRegex(BenchmarkError, 'plan is fixed'):
                        runner.main()
                self.assertEqual((batch / 'meta.json').read_bytes(), original)

    def test_cli_selection_preserves_full_frozen_plan(self):
        batch = self.root / 'selected-plan'
        experiment, config = self.experiment_fixture(batch, case_ids=['a', 'b'], repeat=2,
                                                     modes=['ariadne_traex', 'native_traex'])
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'status': 'finished', 'experiment': config})
        for job in jobs(config):
            self.finished_fixture(batch / job['key'], run_id=job['key'])
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment), '--case', 'b', '--mode', 'native_traex', '--force']), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'run_job', side_effect=self.fake_job) as model, redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 0)
        metadata = json.loads((batch / 'meta.json').read_text())
        self.assertEqual(metadata['planned_runs'], 8)
        self.assertEqual(metadata['selected_runs'], 2)
        self.assertEqual(metadata['experiment']['case_ids'], ['a', 'b'])
        self.assertEqual(metadata['experiment']['repeat'], 2)
        self.assertEqual(len(metadata['experiment']['modes']), 2)
        self.assertEqual(model.call_count, 2)

    def test_deleted_preparing_run_does_not_recreate_repeat(self):
        batch = self.root / 'deleted-prepare'
        experiment, config = self.experiment_fixture(batch)
        job = next(jobs(config))
        repeat = batch / job['key']
        def delete(*args, **kwargs):
            shutil.rmtree(repeat)
            raise BenchmarkError('fixture setup lost its directory')
        with self.local_runner(), mock_patch.object(runner, 'prepare', side_effect=delete), redirect_stdout(io.StringIO()):
            result = runner.run_job(batch, job, config)
        self.assertEqual(result['status'], 'removed')
        self.assertFalse(repeat.exists())
        events = [json.loads(line) for line in (batch / 'run-events.jsonl').read_text().splitlines()]
        self.assertEqual(events[-1]['type'], 'run.ended')
        self.assertEqual(events[-1]['status'], 'removed')

    def test_deleted_active_command_is_reaped_before_requeue(self):
        batch = self.root / 'deleted-active'
        experiment, config = self.experiment_fixture(batch)
        repeat = batch / next(jobs(config))['key']
        pid_file, failures, attempts = self.root / 'deleted-child.pid', [], []
        def execute(mode, task, workspace, runtime, call, **kwargs):
            attempts.append(1)
            if len(attempts) == 1:
                call(self.detached_command(pid_file), 'turn-01')
                raise AssertionError('deleted command must be interrupted')
            self.assertFalse((Path('/proc') / str(self.wait_pid(pid_file))).exists())
            return self.execute_stub(mode, task, workspace, runtime, call, **kwargs)
        def delete():
            try:
                self.wait_pid(pid_file)
                shutil.rmtree(repeat)
            except BaseException as error:
                failures.append(error)
                common.STOP.set()
        deleter = threading.Thread(target=delete)
        with self.local_runner(), mock_patch.object(runner, 'execute', side_effect=execute), \
                mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), redirect_stdout(io.StringIO()):
            deleter.start()
            try:
                self.assertEqual(runner.main(), 0)
            finally:
                deleter.join(timeout=5)
        self.assertFalse(deleter.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(len(attempts), 2)
        self.assertIsNone(state.finish_problem(repeat))
        events = [json.loads(line) for line in (batch / 'run-events.jsonl').read_text().splitlines()]
        self.assertEqual(sum(item['type'] == 'run.requeued' for item in events), 1)

    def test_deleted_completed_repeat_requeues_once(self):
        batch = self.root / 'deleted-completed'
        experiment, config = self.experiment_fixture(batch, case_ids=['a', 'b'],
            trae_homes=[{'id': 'fixture', 'home': str(self.root / 'home'), 'concurrency': 2}])
        first_ready, counts = threading.Event(), {'a': 0, 'b': 0}
        first = batch / 'a/native_traex/repeat-1'
        def execute(batch, job, config, **kwargs):
            counts[job['case_id']] += 1
            if job['case_id'] == 'b':
                self.assertTrue(first_ready.wait(5))
                shutil.rmtree(first)
            result = self.fake_job(batch, job, config, **kwargs)
            if job['case_id'] == 'a':
                first_ready.set()
            return result
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'run_job', side_effect=execute), redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 0)
        self.assertEqual(counts, {'a': 2, 'b': 1})
        events = [json.loads(line) for line in (batch / 'run-events.jsonl').read_text().splitlines()]
        self.assertEqual(sum(item['type'] == 'run.requeued' for item in events), 1)

    def test_deletion_during_collection_returns_to_model_queue(self):
        batch = self.root / 'deleted-collection'
        experiment, config = self.experiment_fixture(batch, postprocess=True)
        repeat = batch / next(jobs(config))['key']
        counts = {'model': 0, 'collection': 0}
        real_collect = collector.collect_batch
        def execute(batch, job, config, *, control=None, **kwargs):
            counts['model'] += 1
            self.finished_fixture(batch / job['key'], run_id=control.run_id, score=100)
            control.bind()
            return {'key': job['key'], 'status': 'finished'}
        def collect(batch, **kwargs):
            counts['collection'] += 1
            if counts['collection'] == 1:
                shutil.rmtree(repeat)
                return [{'key': str(repeat.relative_to(batch)), 'status': 'removed'}]
            return real_collect(batch, **kwargs)
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(runner, 'run_job', side_effect=execute), \
                mock_patch.object(collector, 'collect_batch', side_effect=collect), redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 0)
        self.assertEqual(counts, {'model': 2, 'collection': 2})
        self.assertEqual(state.score_record(repeat)['score'], 100)
        self.assertEqual(json.loads((batch / 'meta.json').read_text())['status'], 'finished')

    def test_stop_prevents_short_command_launch(self):
        marker = self.root / 'must-not-run'
        common.STOP.set()
        with self.assertRaises(common.RunInterrupted):
            common.run_logged([sys.executable, '-c', f'from pathlib import Path; Path({str(marker)!r}).write_text("ran")'],
                              self.root, self.root / 'stopped-command')
        self.assertFalse(marker.exists())

    def test_stop_and_timeout_reap_detached_children(self):
        for reason in ('stop', 'timeout'):
            with self.subTest(reason=reason):
                pid_file = self.root / (reason + '-child.pid')
                stopper = None
                if reason == 'stop':
                    def stop():
                        self.wait_pid(pid_file)
                        common.STOP.set()
                    stopper = threading.Thread(target=stop)
                    stopper.start()
                try:
                    if reason == 'stop':
                        with self.assertRaises(common.RunInterrupted):
                            common.run_logged(self.detached_command(pid_file), self.root, self.root / reason)
                    else:
                        record = common.run_logged(self.detached_command(pid_file), self.root, self.root / reason,
                                                   check=False, timeout=0.4)
                        self.assertTrue(record['timed_out'])
                    self.assertFalse((Path('/proc') / str(self.wait_pid(pid_file))).exists())
                finally:
                    if stopper:
                        stopper.join(timeout=5)
                    common.STOP.clear()

    def test_stop_leaves_queued_runs_for_resume(self):
        batch = self.root / 'stop-resume'
        experiment, config = self.experiment_fixture(batch, repeat=2)
        planned = list(jobs(config))
        def stop(mode, task, workspace, runtime, call, **kwargs):
            common.STOP.set()
            return self.execute_stub(mode, task, workspace, runtime, call, **kwargs)
        with self.local_runner(), mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), redirect_stdout(io.StringIO()):
            with mock_patch.object(runner, 'execute', side_effect=stop) as model:
                self.assertEqual(runner.main(), 1)
                self.assertEqual(model.call_count, 1)
            self.assertFalse((batch / planned[1]['key']).exists())
            self.assertFalse((batch / planned[0]['key'] / 'finished.json').exists())
            self.assertEqual(json.loads((batch / 'meta.json').read_text())['status'], 'interrupted')
            with mock_patch.object(runner, 'execute', side_effect=self.execute_stub) as model:
                self.assertEqual(runner.main(), 0)
                self.assertEqual(model.call_count, 2)
        self.assertTrue(all(state.finished_record(batch / job['key']) is not None for job in planned))

    def test_blocking_cache_lock_can_be_interrupted(self):
        path = self.root / 'cache.lock'
        entered, finished, results = threading.Event(), threading.Event(), []
        def wait():
            entered.set()
            try:
                with lock(path, blocking=True):
                    results.append('acquired')
            except common.RunInterrupted:
                results.append('interrupted')
            finally:
                finished.set()
        with lock(path):
            worker = threading.Thread(target=wait)
            worker.start()
            self.assertTrue(entered.wait(2))
            self.assertFalse(finished.wait(0.05))
            common.STOP.set()
            self.assertTrue(finished.wait(2))
        worker.join(timeout=2)
        self.assertEqual(results, ['interrupted'])

    def test_source_download_cancellation_stops_retries(self):
        from run_scripts import environment
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read1(self, size):
                common.STOP.set()
                return b'partial archive'
        runtime = self.root / 'download-runtime'
        row = {'instance_id': 'fixture__repo-1', 'repo': 'fixture/repo', 'base_commit': '0' * 40}
        with mock_patch.object(environment, 'RUNTIME', runtime), \
                mock_patch.object(environment.urllib.request, 'urlopen', return_value=Response()) as download:
            with self.assertRaises(common.RunInterrupted):
                source_archive(row, self.root / 'download-workspace', self.root / 'download-evidence')
        self.assertEqual(download.call_count, 1)
        self.assertEqual(list((runtime / 'source-archives').glob('*.tar.gz*')), [])

    def test_archive_failure_preserves_primary_error_and_ended_event(self):
        batch = self.root / 'archive-failure'
        experiment, config = self.experiment_fixture(batch)
        job = next(jobs(config))
        with self.local_runner(), mock_patch.object(runner, 'prepare', side_effect=BenchmarkError('primary setup failure')), \
                mock_patch.object(runner, 'archive', side_effect=OSError('archive write failure')), redirect_stdout(io.StringIO()):
            result = runner.run_job(batch, job, config)
        saved = json.loads((batch / job['key'] / 'result.json').read_text())
        error = json.loads((batch / job['key'] / 'error.json').read_text())
        self.assertEqual(result['status'], 'incomplete')
        self.assertEqual(saved['error'], 'primary setup failure')
        self.assertEqual(error['archive_error'], 'archive write failure')
        self.assertFalse((batch / job['key'] / 'finished.json').exists())
        self.assertEqual(json.loads((batch / 'run-events.jsonl').read_text().splitlines()[-1])['type'], 'run.ended')

    def test_early_case_setup_failure_has_terminal_result(self):
        batch = self.root / 'early-failure'
        experiment, config = self.experiment_fixture(batch)
        job = next(jobs(config))
        with self.local_runner(), mock_patch.object(runner.shutil, 'copytree', side_effect=OSError('snapshot copy failed')), redirect_stdout(io.StringIO()):
            result = runner.run_job(batch, job, config)
        self.assertEqual(result['status'], 'incomplete')
        saved = json.loads((batch / job['key'] / 'result.json').read_text())
        self.assertEqual(saved['status'], 'incomplete')
        self.assertIn('snapshot copy failed', saved['error'])
        self.assertTrue((batch / job['key'] / 'error.json').is_file())

    def test_shared_task_instruction_preserves_full_original_for_both_modes(self):
        batch = self.root / 'shared-task-instruction'
        _, config = self.experiment_fixture(batch, modes=['ariadne_traex', 'native_traex'])
        original = 'Implement the supplied task.\n' + ('context\n' * 500) + 'Keep this middle condition and optional requirement.\nFinal constraint.'
        observed = {}

        def execute(mode, task, workspace, runtime, call, **kwargs):
            observed[mode] = task
            return self.execute_stub(mode, task, workspace, runtime, call, **kwargs)

        with self.local_runner(), mock_patch.object(runner, 'execute', side_effect=execute), redirect_stdout(io.StringIO()):
            definition = self.root / 'private-inputs/benchmark_cases/fixture__repo-1/task.md'
            definition.write_text(original)
            for job in jobs(config):
                self.assertEqual(runner.run_job(batch, job, config)['status'], 'finished')
                repeat = batch / job['key']
                sent = json.loads((repeat / 'evidences/messages.json').read_text())[0]['text']
                self.assertEqual(sent, observed[job['mode']['id']])
                self.assertTrue(sent.startswith(TASK_INSTRUCTION + '\n\n' + original))
                self.assertEqual((repeat / 'case_snapshot/task.md').read_text(), original)
                self.assertEqual(json.loads((repeat / 'result.json').read_text())['task_instruction'], instruction_record())
                self.assertIsNone(state.finish_problem(repeat))
        self.assertEqual(set(observed), {'ariadne_traex', 'native_traex'})

    def test_resume_rejects_previous_task_instruction_profile(self):
        batch = self.root / 'old-task-instruction-profile'
        _, config = self.experiment_fixture(batch)
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'experiment': config,
                                       'execution_profile': 'native_no_extensions/v1'})
        before = (batch / 'meta.json').read_bytes()
        with self.assertRaisesRegex(BenchmarkError, 'execution profile is fixed'):
            runner.check_batch_plan(config, batch)
        self.assertEqual((batch / 'meta.json').read_bytes(), before)

    def test_freeze_resume_reuses_verified_model_turn(self):
        batch = self.root / 'freeze-resume'
        experiment, config = self.experiment_fixture(batch)
        job = next(jobs(config))
        with self.local_runner(), mock_patch.object(runner, 'execute', side_effect=self.execute_stub) as model, redirect_stdout(io.StringIO()):
            with mock_patch('run_scripts.runner.candidate.freeze', side_effect=OSError('interrupted freeze')):
                self.assertEqual(runner.run_job(batch, job, config)['status'], 'incomplete')
            self.assertEqual(runner.run_job(batch, job, config)['status'], 'finished')
            self.assertEqual(model.call_count, 1)
        self.assertIsNone(state.finish_problem(batch / job['key']))
        saved = json.loads((batch / job['key'] / 'result.json').read_text())
        self.assertEqual(saved['recovery'][0]['previous_error'], 'interrupted freeze')

    def test_batch_remains_running_and_locked_through_postprocessing(self):
        batch = self.root / 'postprocess-lifecycle'
        experiment, config = self.experiment_fixture(batch, postprocess=True)
        repeat = batch / next(jobs(config))['key']
        self.finished_fixture(repeat, score=100)
        observed = []
        def collect(batch, **kwargs):
            metadata = json.loads((batch / 'meta.json').read_text())
            observed.append((metadata['status'], metadata['phase']))
            with self.assertRaises(common.LockBusy):
                with lock(batch / '.runner.lock'):
                    pass
            return [{'status': 'skipped'}]
        with mock_patch.object(sys, 'argv', ['run.py', str(experiment)]), \
                mock_patch.object(runner, 'valid_record', return_value={'status': 'passed'}), \
                mock_patch.object(collector, 'collect_batch', side_effect=collect), redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(), 0)
        self.assertEqual(observed, [('running', 'collecting')])
        self.assertEqual(json.loads((batch / 'meta.json').read_text())['status'], 'finished')
        self.assertFalse(common.lock_held(batch / '.runner.lock'))

    def test_collector_waits_for_existing_collection_lock(self):
        batch = self.root / 'collector-lock'
        experiment, config = self.experiment_fixture(batch)
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'experiment': config})
        self.finished_fixture(batch / next(jobs(config))['key'], score=100)
        started, finished, results = threading.Event(), threading.Event(), []
        def collect():
            started.set()
            try:
                results.extend(collector.collect_batch(batch))
            finally:
                finished.set()
        with lock(batch / '.collector.lock'):
            worker = threading.Thread(target=collect)
            worker.start()
            self.assertTrue(started.wait(2))
            self.assertFalse(finished.wait(0.05))
        self.assertTrue(finished.wait(3))
        worker.join(timeout=2)
        self.assertEqual([result['status'] for result in results], ['skipped'])

    def test_evaluation_watch_waits_for_collector_to_finish(self):
        batch = self.root / 'watch-upstream'
        experiment, config = self.experiment_fixture(batch)
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'status': 'finished', 'batch_id': 'fixture', 'experiment': config})
        repeat = batch / next(jobs(config))['key']
        self.finished_fixture(repeat)
        first_pass, finished, outcomes = threading.Event(), threading.Event(), []
        actual = evaluator.evaluate_batch
        def evaluate(*args, **kwargs):
            result = actual(*args, **kwargs)
            first_pass.set()
            return result
        def watch():
            try:
                outcomes.append(evaluator.main())
            except BaseException as error:
                outcomes.append(error)
            finally:
                finished.set()
        with mock_patch.object(sys, 'argv', ['evaluate.py', str(batch), '--watch']), \
                mock_patch.object(evaluator, 'evaluate_batch', side_effect=evaluate), \
                mock_patch.object(evaluator, 'WATCH_INTERVAL', 0.02), redirect_stdout(io.StringIO()):
            with lock(batch / '.collector-watch.lock'):
                worker = threading.Thread(target=watch)
                worker.start()
                self.assertTrue(first_pass.wait(3))
                self.assertFalse(finished.is_set())
                self.finished_fixture(repeat, score=100)
            try:
                self.assertTrue(finished.wait(5))
            finally:
                if not finished.is_set():
                    common.STOP.set()
                worker.join(timeout=2)
        self.assertEqual(outcomes, [0])
        self.assertEqual(json.loads((batch / 'summary.json').read_text())['modes']['native_traex']['coverage'], 1)

    def test_collection_watch_rescans_after_runner_finishes(self):
        batch = self.root / 'watch-final-pass'
        experiment, config = self.experiment_fixture(batch)
        metadata = {'runner_kind': 'swebench_local/v1', 'status': 'running', 'batch_id': 'fixture', 'experiment': config}
        write_json(batch / 'meta.json', metadata)
        repeat = batch / next(jobs(config))['key']
        calls = []
        def collect(*args, **kwargs):
            calls.append(1)
            if len(calls) == 1:
                write_json(batch / 'meta.json', {**metadata, 'status': 'finished'})
                return [{'status': 'unfinished'}]
            self.finished_fixture(repeat, score=100)
            return [{'status': 'collected'}]
        with mock_patch.object(sys, 'argv', ['collect.py', str(batch), '--watch']), \
                mock_patch.object(collector, 'collect_batch', side_effect=collect), redirect_stdout(io.StringIO()):
            self.assertEqual(collector.main(), 0)
        self.assertEqual(len(calls), 2)
        self.assertIsNotNone(state.collection_record(repeat))

    def test_watch_detects_dead_runner_and_missing_scores(self):
        batch = self.root / 'dead-runner'
        experiment, config = self.experiment_fixture(batch)
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'status': 'running', 'runner_instance': 'dead', 'batch_id': 'fixture', 'experiment': config})
        with mock_patch.object(sys, 'argv', ['evaluate.py', str(batch), '--watch']), redirect_stdout(io.StringIO()):
            self.assertEqual(evaluator.main(), 1)
        self.assertEqual(json.loads((batch / 'summary.json').read_text())['modes']['native_traex']['coverage'], 0)
        output = io.StringIO()
        with mock_patch.object(sys, 'argv', ['status.py', str(batch)]), redirect_stdout(output):
            status_script.main()
        self.assertEqual(json.loads(output.getvalue())['status'], 'interrupted')

    def test_status_and_evaluation_handle_missing_score_file(self):
        batch = self.root / 'missing-score'
        experiment, config = self.experiment_fixture(batch)
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'status': 'finished', 'batch_id': 'fixture', 'experiment': config})
        repeat = batch / next(jobs(config))['key']
        self.finished_fixture(repeat, score=100)
        (repeat / 'evaluation/score.json').unlink()
        output = io.StringIO()
        with mock_patch.object(sys, 'argv', ['status.py', str(batch)]), redirect_stdout(output):
            status_script.main()
        self.assertEqual(json.loads(output.getvalue())['modes']['native_traex']['scored'], 0)
        self.assertEqual(aggregate(batch)['modes']['native_traex']['coverage'], 0)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(evaluate(repeat)['status'], 'scored')
        self.assertEqual(state.score_record(repeat)['score'], 100)

    def test_standalone_postprocessing_reports_missing_planned_runs(self):
        batch = self.root / 'missing-planned-run'
        experiment, config = self.experiment_fixture(batch)
        write_json(batch / 'meta.json', {'runner_kind': 'swebench_local/v1', 'status': 'finished', 'batch_id': 'fixture', 'experiment': config})
        for module in (collector, evaluator):
            with self.subTest(module=module.__name__), \
                    mock_patch.object(sys, 'argv', ['postprocess.py', str(batch)]), redirect_stdout(io.StringIO()):
                self.assertEqual(module.main(), 1)
        self.assertEqual(json.loads((batch / 'summary.json').read_text())['modes']['native_traex']['coverage'], 0)


if __name__ == '__main__':
    unittest.main()
