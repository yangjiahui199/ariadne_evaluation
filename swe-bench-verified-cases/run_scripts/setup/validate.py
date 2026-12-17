#!/usr/bin/env python3
"""Validate baseline and official reference repair using local environments."""

import argparse
import json
from pathlib import Path
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from run_scripts.common import ROOT, RUNTIME, BenchmarkError, case_ids, identifier, lock, object_hash, read_json, read_experiment, run_logged, sha256, utc, write_json
from run_scripts.environment import apply_patch, environment_variables, install_project, prepare, reset_test_files, run_tests, local_base
from run_scripts.official import grade, verify_sources


def input_signature(row, environment):
    return object_hash({'row': row, 'environment': environment, 'grading_revision': verify_sources()})


def valid_record(case_id, *, row=None, environment=None):
    row = row if row is not None else read_json(ROOT / 'cases' / (case_id + '.json'))
    environment = environment if environment is not None else read_json(ROOT / 'benchmark_cases' / case_id / 'environment.json')
    if row['instance_id'] != case_id:
        raise BenchmarkError('Validation input does not match the requested case')
    path = RUNTIME / 'validation' / case_id / 'result.json'
    if not path.is_file():
        return None
    result = read_json(path)
    if result.get('status') != 'passed' or result.get('input_signature') != input_signature(row, environment):
        return None
    for key in ['baseline_log', 'gold_log']:
        record = result[key]
        file = ROOT / record['path']
        if not file.is_file() or sha256(file) != record['sha256']:
            return None
        method = environment.get('log_normalization')
        if method:
            from run_scripts.log_normalization import django_aliases, pytest_status_aliases
            raw = file.with_name('test-output.raw.log')
            if not raw.is_file():
                return None
            processor = django_aliases if method == 'django_unittest_identifier_aliases' else pytest_status_aliases
            expected, aliases = processor(raw.read_text(encoding='utf-8'))
            if file.read_text(encoding='utf-8') != expected:
                return None
    return result


def validate(case_id, force=False, *, row=None, environment=None):
    row = row if row is not None else read_json(ROOT / 'cases' / (case_id + '.json'))
    environment = environment if environment is not None else read_json(ROOT / 'benchmark_cases' / case_id / 'environment.json')
    previous = valid_record(case_id, row=row, environment=environment)
    if previous and not force:
        print(f'[validate] {case_id}: cached passed', flush=True)
        return previous
    root = RUNTIME / 'validation' / case_id
    with lock(RUNTIME / 'locks' / f'validate-{case_id}.lock', blocking=True) as fd:
        current = valid_record(case_id, row=row, environment=environment)
        if current and not force:
            return current
        if root.exists():
            shutil.rmtree(root)
        root.mkdir(parents=True)
        write_json(root / 'inputs.json', {'row': row, 'environment': environment})
        workspace, prefix = root / 'workspace', root / '.runtime/env'
        setup = root / 'evidences/setup'
        result = {'schema_version': 'swebench.validation/v1', 'case_id': case_id, 'backend': 'local',
                  'started_at': utc(), 'input_signature': input_signature(row, environment), 'status': 'running'}
        write_json(root / 'result.json', result)
        phase = 'setup'
        try:
            print(f'[validate] {case_id}: prepare local source and Python {environment["python"]}', flush=True)
            env = prepare(row, environment, workspace, prefix, setup, lock_fds=(fd,))
            phase = 'baseline'
            result['phase'] = phase
            write_json(root / 'result.json', result)
            baseline_evidence = root / 'evidences/baseline'
            reset_test_files(row, workspace, baseline_evidence, env)
            apply_patch(workspace, row['test_patch'], baseline_evidence, 'apply-tests', env=env)
            log, command = run_tests(row, environment, workspace, prefix, baseline_evidence, lock_fds=(fd,))
            baseline = grade(row, environment, '', log)
            result['baseline'] = baseline
            result['baseline_log'] = {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}
            write_json(root / 'result.json', result)
            report = baseline['official_report'].get('tests_status', {})
            f2p, p2p = report.get('FAIL_TO_PASS', {}), report.get('PASS_TO_PASS', {})
            if not baseline['valid_test_run']:
                raise BenchmarkError('Baseline did not produce valid official test output')
            if len(f2p.get('failure', [])) != len(json.loads(row['FAIL_TO_PASS'])):
                raise BenchmarkError('The local baseline does not reproduce every declared F2P failure')
            result['baseline_p2p_all_passed'] = len(p2p.get('success', [])) == len(json.loads(row['PASS_TO_PASS']))
            if not result['baseline_p2p_all_passed']:
                result['baseline_p2p_diagnostic'] = 'Some oracle-added failing tests may affect later baseline tests; the reference repair must still pass every declared P2P condition.'
            phase = 'gold'
            result['phase'] = phase
            write_json(root / 'result.json', result)
            gold_evidence = root / 'evidences/gold'
            run_logged(['git', 'reset', '--hard', local_base(workspace, row)], workspace, gold_evidence / 'reset', env=env)
            run_logged(['git', 'clean', '-fd'], workspace, gold_evidence / 'clean', env=env)
            apply_patch(workspace, row['patch'], gold_evidence, 'apply-reference', env=env)
            install_project(workspace, prefix, gold_evidence, environment, sandbox=True, lock_fds=(fd,))
            reset_test_files(row, workspace, gold_evidence, env)
            apply_patch(workspace, row['test_patch'], gold_evidence, 'apply-tests', env=env)
            log, command = run_tests(row, environment, workspace, prefix, gold_evidence, lock_fds=(fd,))
            gold = grade(row, environment, row['patch'], log)
            result['gold'] = gold
            result['gold_log'] = {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}
            if not gold['official_report'].get('resolved'):
                raise BenchmarkError('The official reference repair does not resolve the case in this local environment')
            result.update(status='passed', ended_at=utc(),
                          requirements_freeze=str((setup / 'requirements.freeze.txt').relative_to(ROOT)))
            print(f'[validate] {case_id}: baseline reproduced; reference resolved', flush=True)
        except Exception as error:
            result.update(status='failed', phase=phase, reason=str(error), ended_at=utc())
            print(f'[validate] {case_id}: {phase} failed; {str(error).splitlines()[0]}', flush=True)
        write_json(root / 'result.json', result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment', nargs='?', help='可选的实验配置文件或目录')
    parser.add_argument('--case', action='append', dest='cases')
    parser.add_argument('--all', action='store_true')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    ids = case_ids() if args.all else args.cases
    if not ids and args.experiment:
        ids = read_experiment(args.experiment).get('case_ids')
    if not ids:
        parser.error('Use an experiment configuration, --case ID or --all')
    if not isinstance(ids, list) or any(not isinstance(cid, str) for cid in ids) or len(ids) != len(set(ids)):
        raise BenchmarkError('Validation case_ids must be a list of distinct IDs')
    for case_id in ids:
        identifier(case_id)
    results = []
    for case_id in ids:
        results.append(validate(case_id, args.force))
    summary = {'backend': 'local', 'checked': len(results),
               'passed': sum(row['status'] == 'passed' for row in results),
               'failed': [row['case_id'] for row in results if row['status'] != 'passed']}
    write_json(RUNTIME / 'validation/last-summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 1 if summary['failed'] else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BenchmarkError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
