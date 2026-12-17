#!/usr/bin/env python3
"""Collect immutable run evidence and independently execute official acceptance tests."""

import argparse
from contextlib import nullcontext
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from run_scripts.common import ROOT, STOP, BenchmarkError, LockBusy, RunDirectoryRemoved, RunInterrupted, batch_path, check_cancel, event, lock, object_hash, read_json, read_batch_meta, repeats, runner_running, sha256, stop_signals, utc, write_json
from run_scripts.state import READ_ERRORS, RunControl, TERMINAL, collection_record, finish_problem, finished_record, optional_json
from run_scripts.environment import apply_patch, install_project, prepare, reset_test_files, run_tests
from run_scripts.official import grade

WATCH_INTERVAL = 30

def usage_from_archive(repeat, result):
    totals, sessions = {}, set()
    source = repeat / 'evidences/trae/sessions'
    for path in source.rglob('*.jsonl') if source.exists() else []:
        if any(part.endswith('.artifacts') for part in path.parts):
            continue
        sid, latest = None, None
        for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            payload = event.get('payload', {})
            if event.get('type') == 'session_meta':
                sid = payload.get('id')
            if event.get('type') == 'event_msg' and payload.get('type') == 'token_count':
                latest = (payload.get('info') or {}).get('total_token_usage')
        if sid:
            sessions.add(sid)
            if latest:
                totals[sid] = latest
    if totals:
        values = {key: sum(value.get(key, 0) for value in totals.values())
                  for key in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'total_tokens']}
    else:
        raw = result.get('turn', {}).get('model_usage', {})
        values = {key: raw.get(key) for key in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'total_tokens']}
    return {**values, 'session_count': len(sessions), 'coverage': 'known_sessions' if totals else 'partial_or_unknown'}


def completion_diagnostics(repeat, result):
    if result['mode'] == 'native_traex':
        return {'status': 'not_applicable', 'count': None, 'observed_count': 0}
    sid = result.get('turn', {}).get('session_id')
    path = repeat / 'evidences/ariadne/sessions' / str(sid) / 'events.jsonl'
    if not path.is_file():
        return {'status': 'unknown', 'count': None, 'observed_count': 0}
    rows, invalid = [], False
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            invalid = True
    blocked = {row.get('completion_gate_id') or str(row.get('seq')) for row in rows
               if row.get('type') == 'completion_gate.evaluated' and row.get('status') == 'incomplete_continue'}
    sequence = [row.get('seq') for row in rows]
    complete = bool(sequence) and not invalid and all(isinstance(number, int) for number in sequence)
    if complete:
        complete = sequence == list(range(sequence[0], sequence[0] + len(sequence))) and sequence[0] in {0, 1}
    return {'status': 'known' if complete else 'unknown', 'count': len(blocked) if complete else None,
            'observed_count': len(blocked), 'log': {'path': str(path.relative_to(ROOT)), 'sha256': sha256(path)}}


def _collect(repeat, force=False):
    repeat = Path(repeat)
    batch = repeat.parents[2]
    key = str(repeat.relative_to(batch))
    if finished_record(repeat) is None:
        saved = optional_json(repeat / 'result.json') or {}
        invalid = (repeat / 'finished.json').is_file() or saved.get('status') in TERMINAL
        return {'key': key, 'status': 'failed' if invalid else 'unfinished', 'error': finish_problem(repeat)}
    with lock(batch / '.run-locks' / (key + '.lock'), blocking=True) as fd:
        result = read_json(repeat / 'result.json')
        if finished_record(repeat) is None:
            return {'key': key, 'status': 'unfinished'}
        control = RunControl(repeat)
        control.bind(result['run_id'])
        check_cancel(control.check)
        candidate = result['candidate']
        patch_path = ROOT / candidate['path']
        if not patch_path.is_file() or sha256(patch_path) != candidate['sha256']:
            raise BenchmarkError('Frozen candidate patch is missing or changed')
        snapshot = repeat / 'case_snapshot'
        row = read_json(snapshot / 'evaluation/raw_case.json')
        environment = read_json(snapshot / 'environment.json')
        rules = read_json(snapshot / 'evaluation/scoring.json')
        if object_hash(row) != result['source_sha256'] or row['instance_id'] != result['case_id']:
            raise BenchmarkError('Case snapshot does not match this run')
        signature = object_hash({'run': result['run_id'], 'candidate': candidate['sha256'], 'row': row,
                                 'environment': environment, 'rules': rules})
        target = repeat / 'collection'
        if not force and collection_record(repeat) is not None:
            return {'key': key, 'status': 'skipped'}
        check_cancel(control.check)
        if target.exists():
            shutil.rmtree(target)
        target.mkdir()
        old_score_marker = repeat / 'evaluation/success.json'
        old_score_marker.unlink(missing_ok=True)
        workspace, prefix = target / 'workspace', target / '.runtime/env'
        evidence = target / 'verification'
        patch = patch_path.read_text(encoding='utf-8')
        collected = {'schema_version': 'swebench.collected/v1', 'input_signature': signature,
                     'run': {'run_id': result['run_id'], 'case_id': result['case_id'], 'mode': result['mode'],
                             'repeat': result['repeat'], 'runner_status': result['status'],
                             'started_at': result['started_at'], 'ended_at': result['ended_at'], 'backend': 'local'},
                     'candidate': candidate, 'tests': {}, 'evidences': [],
                     'model_usage': usage_from_archive(repeat, result),
                     'completion': completion_diagnostics(repeat, result), 'collected_at': utc()}
        event(batch / 'postprocess-events.jsonl', 'collect.started', key=key, run_id=result['run_id'])
        try:
            requirements = (snapshot / 'evaluation/requirements.lock').read_text().splitlines()
            env = prepare(row, environment, workspace, prefix, evidence / 'setup', requirements=requirements,
                          lock_fds=(fd,), cancel_check=control.check)
            try:
                apply_patch(workspace, patch, evidence, 'apply-candidate', env=env, lock_fds=(fd,), cancel_check=control.check)
            except RunInterrupted:
                raise
            except BenchmarkError as error:
                collected['tests'] = {'candidate_applied': False, 'valid_test_run': False,
                                      'official_report': {'resolved': False, 'patch_successfully_applied': False,
                                                          'infra_failure': False}, 'reason': str(error)}
            else:
                try:
                    install_project(workspace, prefix, evidence / 'candidate-install', environment,
                                    sandbox=True, lock_fds=(fd,), cancel_check=control.check)
                    reset_test_files(row, workspace, evidence, env, lock_fds=(fd,), cancel_check=control.check)
                    apply_patch(workspace, row['test_patch'], evidence, 'apply-official-tests', env=env,
                                lock_fds=(fd,), cancel_check=control.check)
                    log, command = run_tests(row, environment, workspace, prefix, evidence,
                                             lock_fds=(fd,), cancel_check=control.check)
                    facts = grade(row, environment, patch, log)
                    collected['tests'] = {'candidate_applied': True, **facts, 'command': command,
                                          'log': {'path': str(log.relative_to(ROOT)), 'sha256': sha256(log)}}
                    collected['evidences'].append(collected['tests']['log'])
                    for name in ['test-output.raw.log', 'normalization.json']:
                        original = log.with_name(name)
                        if original.is_file():
                            collected['evidences'].append({'path': str(original.relative_to(ROOT)), 'sha256': sha256(original)})
                except RunInterrupted:
                    raise
                except BenchmarkError as error:
                    collected['tests'] = {'candidate_applied': True, 'valid_test_run': False,
                                          'official_report': {'resolved': False, 'patch_successfully_applied': True,
                                                              'infra_failure': False},
                                          'failure_kind': 'candidate_setup_or_test_patch_failed', 'reason': str(error)}
            check_cancel(control.check)
            if read_json(repeat / 'result.json')['run_id'] != result['run_id']:
                raise BenchmarkError('Run was replaced while collecting')
            collected['evidences'].append({'path': str(patch_path.relative_to(ROOT)), 'sha256': candidate['sha256']})
            if collected['completion'].get('log'):
                collected['evidences'].append(collected['completion']['log'])
            write_json(target / 'collected.json', collected)
            check_cancel(control.check)
            write_json(target / 'success.json', {'run_id': result['run_id'], 'input_signature': signature,
                                                'sha256': sha256(target / 'collected.json'), 'ended_at': utc()})
            print(f'[collect] {key}: resolved={collected["tests"]["official_report"]["resolved"]}', flush=True)
            event(batch / 'postprocess-events.jsonl', 'collect.finished', key=key, resolved=collected['tests']['official_report']['resolved'])
            return {'key': key, 'status': 'collected'}
        except RunDirectoryRemoved:
            return {'key': key, 'status': 'removed'}
        except Exception as error:
            control.check()
            write_json(target / 'error.json', {'run_id': result['run_id'], 'error': str(error), 'at': utc()})
            event(batch / 'postprocess-events.jsonl', 'collect.failed', key=key, error=str(error))
            print(f'[collect] {key}: failed; {str(error).splitlines()[0]}', flush=True)
            if isinstance(error, RunInterrupted):
                raise
            return {'key': key, 'status': 'failed'}


def collect(repeat, force=False):
    try:
        return _collect(Path(repeat), force)
    except LockBusy:
        return {'key': str(Path(repeat).relative_to(Path(repeat).parents[2])), 'status': 'busy'}
    except RunDirectoryRemoved:
        return {'key': str(Path(repeat).relative_to(Path(repeat).parents[2])), 'status': 'removed'}


def collect_batch(batch, force=False, concurrency=2, cases=None, modes=None, repeat_number=None):
    batch = batch_path(batch)
    read_batch_meta(batch)
    if type(concurrency) is not int or concurrency < 1:
        raise BenchmarkError('Collection concurrency must be a positive integer')
    with lock(batch / '.collector.lock', blocking=True):
        selected = [path for path in repeats(batch) if (not cases or path.parents[1].name in cases)
                    and (not modes or path.parent.name in modes)
                    and (not repeat_number or path.name == f'repeat-{repeat_number}')]
        def safe_collect(path):
            try:
                return collect(path, force)
            except RunInterrupted:
                raise
            except READ_ERRORS as error:
                return {'key': str(path.relative_to(batch)), 'status': 'failed', 'error': str(error)}
        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            results = list(executor.map(safe_collect, selected))
        write_json(batch / 'collection-summary.json', {'results': results, 'ended_at': utc()})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', help='实验配置文件／目录，批次 ID 或批次目录')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--concurrency', type=int, default=2)
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--case', action='append', dest='cases')
    parser.add_argument('--mode', action='append', dest='modes')
    parser.add_argument('--repeat', type=int, dest='repeat_number')
    args = parser.parse_args()
    args.batch = batch_path(args.batch)
    read_batch_meta(args.batch)
    results, final_pass = [], False
    watch_lock = lock(args.batch / '.collector-watch.lock', blocking=True) if args.watch else nullcontext()
    try:
        with stop_signals(), watch_lock:
            while True:
                check_cancel()
                results = collect_batch(args.batch, args.force, args.concurrency, args.cases, args.modes, args.repeat_number)
                if not args.watch:
                    break
                if runner_running(args.batch):
                    final_pass = False
                    STOP.wait(WATCH_INTERVAL)
                elif not final_pass:
                    # Rescan once after observing the runner's actual final state.
                    final_pass = True
                else:
                    break
                args.force = False
    except RunInterrupted:
        return 1
    print(json.dumps({'collected': sum(row['status'] == 'collected' for row in results),
                      'failed': sum(row['status'] == 'failed' for row in results)}))
    inactive = not runner_running(args.batch)
    return 1 if any(row['status'] == 'failed' or ((args.watch or inactive) and row['status'] in {'unfinished', 'busy', 'removed'}) for row in results) else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BenchmarkError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
