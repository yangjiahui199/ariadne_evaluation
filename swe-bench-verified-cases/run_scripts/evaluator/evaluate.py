#!/usr/bin/env python3
"""Recheck collected evidence and score with the pinned official resolution rule."""

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from run_scripts.common import ROOT, STOP, BenchmarkError, LockBusy, RunDirectoryRemoved, RunInterrupted, batch_path, check_cancel, lock, lock_held, object_hash, read_json, read_batch_meta, repeats, runner_running, sha256, stop_signals, utc, write_json
from run_scripts.state import READ_ERRORS, RunControl, finish_problem, score_record
from run_scripts.official import grade

WATCH_INTERVAL = 30

def test_counts(required, report, statuses):
    missing = set(required) - set(statuses)
    return {
        'passed': len(report.get('success', [])),
        'failed': sum(name not in missing for name in report.get('failure', [])),
        'required': len(required),
        'unknown': len(missing),
    }


def _evaluate(repeat, force=False):
    batch = repeat.parents[2]
    key = str(repeat.relative_to(batch))
    if not (repeat / 'collection/success.json').is_file():
        return {'key': key, 'status': 'uncollected'}
    with lock(batch / '.run-locks' / (key + '.lock'), blocking=True):
        source = repeat / 'collection/collected.json'
        if not (repeat / 'collection/success.json').is_file():
            return {'key': key, 'status': 'uncollected'}
        success = read_json(repeat / 'collection/success.json')
        if not source.is_file() or sha256(source) != success['sha256']:
            raise BenchmarkError(f'Collected facts changed: {source}')
        facts = read_json(source)
        result = read_json(repeat / 'result.json')
        control = RunControl(repeat)
        control.bind(result['run_id'])
        check_cancel(control.check)
        if facts['run']['run_id'] != result['run_id'] or success['run_id'] != result['run_id']:
            raise BenchmarkError('Collection belongs to another run generation')
        for evidence in facts['evidences']:
            path = ROOT / evidence['path']
            if not path.is_file() or sha256(path) != evidence['sha256']:
                raise BenchmarkError(f'Evidence changed: {path}')
        problem = finish_problem(repeat)
        if problem is not None:
            raise BenchmarkError(f'Run completion evidence is invalid: {problem}')
        snapshot = repeat / 'case_snapshot'
        row = read_json(snapshot / 'evaluation/raw_case.json')
        env = read_json(snapshot / 'environment.json')
        rules = read_json(snapshot / 'evaluation/scoring.json')
        if rules['total_points'] != 100 or sum(item['max_points'] for r in rules['rounds'] for item in r['requirements']) != 100:
            raise BenchmarkError('Invalid fixed scoring allocation')
        expected_signature = object_hash({'run': result['run_id'], 'candidate': facts['candidate']['sha256'],
                                          'row': row, 'environment': env, 'rules': rules})
        if facts['input_signature'] != expected_signature:
            raise BenchmarkError('Collection does not match the frozen scoring inputs')
        target = repeat / 'evaluation'
        signature = object_hash({'collection': sha256(source), 'rules': rules})
        if not force and (target / 'success.json').is_file():
            saved = read_json(target / 'success.json')
            if saved['input_signature'] == signature and (target / 'score.json').is_file() and sha256(target / 'score.json') == saved['sha256']:
                return {'key': key, 'status': 'skipped'}
        tests = facts['tests']
        if tests.get('candidate_applied') and tests.get('log'):
            report = grade(row, env, (ROOT / facts['candidate']['path']).read_text(), ROOT / tests['log']['path'])
            if report['official_report'] != tests['official_report'] or report['status_map'] != tests['status_map']:
                raise BenchmarkError('Official test interpretation differs from collected facts')
            report = report['official_report']
        else:
            report = tests['official_report']
            if report.get('resolved'):
                raise BenchmarkError('A run without official test evidence cannot be resolved')
        resolved = bool(report['resolved'])
        test_status = report.get('tests_status', {})
        metrics = {'resolved': resolved, 'infra_failure': report.get('infra_failure', False),
                   'runner_status': facts['run']['runner_status'], 'backend': 'local',
                   'completion_blocked_count': facts.get('completion', {}).get('count'),
                   'completion_blocked_status': facts.get('completion', {}).get('status', 'unknown'),
                   'model_usage': facts['model_usage']}
        for key_name in ['FAIL_TO_PASS', 'PASS_TO_PASS']:
            item = test_status.get(key_name, {})
            metrics[key_name] = test_counts(json.loads(row[key_name]), item, tests.get('status_map', {}))
        score = {'schema_version': 'swebench.score/v1', 'run': facts['run'],
                 'score_allocation': 'swebench_resolved', 'score': 100 if resolved else 0, 'max_score': 100,
                 'reliable_completion': resolved, 'grading_revision': rules['grading_revision'],
                 'metrics': metrics, 'official_report': report, 'scored_at': utc()}
        check_cancel(control.check)
        write_json(target / 'score.json', score)
        check_cancel(control.check)
        write_json(target / 'success.json', {'run_id': result['run_id'], 'input_signature': signature,
                                            'sha256': sha256(target / 'score.json'), 'ended_at': utc()})
        print(f'[score] {facts["run"]["case_id"]}/{facts["run"]["mode"]}/repeat-{facts["run"]["repeat"]}: {score["score"]}/100', flush=True)
        return {'key': key, 'status': 'scored'}


def evaluate(repeat, force=False):
    try:
        return _evaluate(Path(repeat), force)
    except LockBusy:
        return {'key': str(Path(repeat).relative_to(Path(repeat).parents[2])), 'status': 'busy'}
    except RunDirectoryRemoved:
        return {'key': str(Path(repeat).relative_to(Path(repeat).parents[2])), 'status': 'removed'}


def aggregate(batch):
    meta = read_json(batch / 'meta.json')
    config = meta['experiment']
    summary = {'schema_version': 'swebench.summary/v1', 'backend': 'local', 'batch_id': meta['batch_id'],
               'case_count': len(config['case_ids']), 'repeat': config['repeat'], 'modes': {}, 'updated_at': utc()}
    for mode in config['modes']:
        mode_id = mode if isinstance(mode, str) else mode['id']
        rows, per_case = [], {}
        for case_id in config['case_ids']:
            case_rows = []
            for number in range(1, config['repeat'] + 1):
                score = score_record(batch / case_id / mode_id / f'repeat-{number}')
                if score is not None:
                    case_rows.append(score)
            rows.extend(case_rows)
            per_case[case_id] = {'scored_repeats': len(case_rows), 'planned_repeats': config['repeat'],
                                 'resolved_repeats': sum(row['metrics']['resolved'] for row in case_rows),
                                 'mean_score': sum(row['score'] for row in case_rows) / config['repeat'] if len(case_rows) == config['repeat'] else None}
        expected = len(config['case_ids']) * config['repeat']
        resolved = sum(row['metrics']['resolved'] for row in rows)
        summary['modes'][mode_id] = {'planned_runs': expected, 'scored_runs': len(rows), 'resolved_runs': resolved,
                                    'resolved_rate': resolved / expected if len(rows) == expected else None,
                                    'resolved_rate_lower_bound': resolved / expected,
                                    'score_mean': sum(item['mean_score'] for item in per_case.values()) / len(per_case) if len(rows) == expected else None,
                                    'infra_failures': sum(row['metrics']['infra_failure'] for row in rows),
                                    'coverage': len(rows) / expected, 'cases': per_case}
    write_json(batch / 'summary.json', summary)
    return summary


def evaluate_batch(batch, force=False, cases=None, modes=None, repeat_number=None):
    batch = batch_path(batch)
    read_batch_meta(batch)
    results = []
    with lock(batch / '.evaluator.lock', blocking=True):
        for repeat in repeats(batch):
            if (cases and repeat.parents[1].name not in cases) or (modes and repeat.parent.name not in modes) or (repeat_number and repeat.name != f'repeat-{repeat_number}'):
                continue
            try:
                results.append(evaluate(repeat, force))
            except RunInterrupted:
                raise
            except READ_ERRORS as error:
                (repeat / 'evaluation/success.json').unlink(missing_ok=True)
                results.append({'key': str(repeat.relative_to(batch)), 'status': 'failed', 'error': str(error)})
        summary = aggregate(batch)
        write_json(batch / 'evaluation-summary.json', {'results': results, 'ended_at': utc()})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', help='实验配置文件／目录，批次 ID 或批次目录')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--case', action='append', dest='cases')
    parser.add_argument('--mode', action='append', dest='modes')
    parser.add_argument('--repeat', type=int, dest='repeat_number')
    args = parser.parse_args()
    args.batch = batch_path(args.batch)
    read_batch_meta(args.batch)
    results, final_pass = [], False
    watch_lock = lock(args.batch / '.evaluator-watch.lock', blocking=True) if args.watch else nullcontext()
    try:
        with stop_signals(), watch_lock:
            while True:
                check_cancel()
                results = evaluate_batch(args.batch, args.force, args.cases, args.modes, args.repeat_number)
                if not args.watch:
                    break
                upstream = (runner_running(args.batch) or lock_held(args.batch / '.collector.lock')
                            or lock_held(args.batch / '.collector-watch.lock'))
                if upstream:
                    final_pass = False
                    STOP.wait(WATCH_INTERVAL)
                elif not final_pass:
                    final_pass = True
                else:
                    break
                args.force = False
    except RunInterrupted:
        return 1
    print(json.dumps({'scored': sum(row['status'] == 'scored' for row in results),
                      'failed': sum(row['status'] == 'failed' for row in results)}))
    inactive = not runner_running(args.batch)
    return 1 if any(row['status'] == 'failed' or ((args.watch or inactive) and row['status'] in {'uncollected', 'busy', 'removed'}) for row in results) else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BenchmarkError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
