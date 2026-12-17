#!/usr/bin/env python3
"""Schedule isolated local SWE-bench runs with native Ariadne and native TraeX."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import uuid
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from run_scripts.common import ROOT, STOP, BenchmarkError, RunDirectoryRemoved, RunInterrupted, batch_path, check_cancel, event, identifier, lock, object_hash, read_json, read_experiment, run_logged, stop_signals, utc, write_json
from run_scripts.environment import prepare, public_helper, local_base
from run_scripts.runner.adapters import EXECUTION_PROFILE, archive, execute, model_home, model_defaults
from run_scripts.runner.task_prompt import instruction_record, prepare_model_task
from run_scripts.setup.validate import valid_record, validate
from run_scripts.state import RunControl, TERMINAL, directory_identity, finish_problem, finished_record, optional_json, score_record

MODES = {'ariadne_traex', 'native_traex'}
MODEL_SETTINGS = ('model', 'model_provider', 'model_reasoning_effort')
RUN_DEFAULTS = {'dry_run': False, 'validate': True, 'postprocess': True, 'force': False}


def resolve_home_pool(entries):
    if not isinstance(entries, list) or not entries:
        raise BenchmarkError('trae_homes must be a nonempty list')
    homes, ids, paths = [], set(), set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise BenchmarkError('Each trae_homes entry must be an object')
        home = dict(entry)
        home_id = home.get('id')
        if not isinstance(home_id, str) or not home_id or home_id in ids:
            raise BenchmarkError('Home IDs must be nonempty and distinct')
        ids.add(home_id)
        disabled = home.setdefault('disabled', False)
        if type(disabled) is not bool:
            raise BenchmarkError('Home disabled must be a JSON boolean')
        capacity = home.get('concurrency')
        if type(capacity) is not int or capacity < 1:
            raise BenchmarkError('Each Home concurrency must be a positive integer')
        source = home.get('home', home.get('auth_home'))
        if source is None:
            source = os.environ.get('TRAECLI_HOME') or str(Path.home() / '.trae/cli')
        if not isinstance(source, str) or not source or not Path(source).expanduser().is_absolute():
            raise BenchmarkError('Home home must be an absolute directory path')
        home['home'] = str(Path(source).expanduser().resolve())
        home.pop('auth_home', None)
        if not disabled:
            if home['home'] in paths:
                raise BenchmarkError('Enabled Home directories must be distinct')
            paths.add(home['home'])
        homes.append(home)
    if not any(not home['disabled'] for home in homes):
        raise BenchmarkError('The experiment has no enabled Home')
    return homes


def resolve_execution_config(config, args, *, selection=True):
    """Read normal execution settings from the experiment; CLI values override."""
    if not isinstance(config, dict):
        raise BenchmarkError('Experiment configuration must be a JSON object')
    config = dict(config)
    experiment_id = config.get('experiment_id')
    if not isinstance(experiment_id, str) or not experiment_id:
        raise BenchmarkError('experiment_id must be a nonempty string')
    config['batch_id'] = args.batch_id if args.batch_id is not None else config.get('batch_id', experiment_id)
    if not isinstance(config['batch_id'], str) or not config['batch_id']:
        raise BenchmarkError('batch_id must be a nonempty string')
    for name, default in RUN_DEFAULTS.items():
        override = getattr(args, name)
        value = override if override is not None else config.get(name, default)
        if type(value) is not bool:
            raise BenchmarkError(f'{name} must be a JSON boolean')
        config[name] = value
    config.setdefault('git_baseline', True)
    if config['git_baseline'] is not True:
        raise BenchmarkError('SWE-bench local runs require git_baseline=true for the declared source baseline')
    # Historical global limits have no effect; Home slots define the whole pool.
    config.pop('max_concurrency', None)
    config.pop('max_cpu_load', None)
    config['trae_homes'] = resolve_home_pool(config.get('trae_homes'))
    config['home_concurrency'] = sum(home['concurrency'] for home in config['trae_homes'] if not home['disabled'])
    config.setdefault('collection_concurrency', 2)
    for name in ('repeat', 'collection_concurrency'):
        value = config.get(name)
        if type(value) is not int or value < 1:
            raise BenchmarkError(f'{name} must be a positive integer')
    if selection and args.cases:
        config['case_ids'] = args.cases
    if selection and args.modes:
        config['modes'] = [{'id': mode} for mode in args.modes]
    ids = config.get('case_ids')
    if not isinstance(ids, list) or not ids or any(not isinstance(cid, str) for cid in ids):
        raise BenchmarkError('case_ids must be a nonempty list of case IDs')
    if len(ids) != len(set(ids)):
        raise BenchmarkError('case_ids must not contain duplicates; use repeat for repeated runs')
    modes = config.get('modes')
    if not isinstance(modes, list) or not modes:
        raise BenchmarkError('modes must be a nonempty list')
    mode_ids = [mode if isinstance(mode, str) else mode.get('id') if isinstance(mode, dict) else None for mode in modes]
    if any(not isinstance(mode, str) or mode not in MODES for mode in mode_ids) or len(mode_ids) != len(set(mode_ids)):
        raise BenchmarkError('modes must contain distinct ariadne_traex/native_traex entries')
    for key in MODEL_SETTINGS:
        value = args.model if key == 'model' and args.model is not None else config.get(key)
        if value is not None and (not isinstance(value, str) or not value):
            raise BenchmarkError(f'{key} must be a nonempty string')
    return config


def plan_inputs(config):
    return {'case_ids': config['case_ids'], 'repeat': config['repeat'], 'git_baseline': config.get('git_baseline', True),
            'modes': [dict(mode) if isinstance(mode, dict) else {'id': mode} for mode in config['modes']]}


def check_batch_plan(config, batch):
    if not (batch / 'meta.json').is_file():
        return None
    saved = read_json(batch / 'meta.json')
    if saved.get('runner_kind') != 'swebench_local/v1':
        raise BenchmarkError('Refusing a batch owned by another runner')
    if saved.get('execution_profile') not in {None, EXECUTION_PROFILE}:
        raise BenchmarkError('Batch execution profile is fixed; use a new batch ID for the current task instructions')
    try:
        unchanged = plan_inputs(saved['experiment']) == plan_inputs(config)
    except (KeyError, TypeError) as error:
        raise BenchmarkError('Existing batch has no valid frozen execution plan') from error
    if not unchanged:
        raise BenchmarkError('Batch case/mode/repeat plan is fixed; use a new batch ID for a different experiment. '
                             'Use --case/--mode only to select work within the original plan.')
    return saved


def select_jobs(planned, args):
    for selected, declared, name in [(args.cases, {job['case_id'] for job in planned}, 'case'),
                                      (args.modes, {job['mode']['id'] for job in planned}, 'mode')]:
        if selected and not set(selected) <= declared:
            raise BenchmarkError(f'Selected {name} is outside the declared batch plan')
    return [job for job in planned if (not args.cases or job['case_id'] in args.cases)
            and (not args.modes or job['mode']['id'] in args.modes)]


def resolve_model_settings(config, batch, override=None):
    saved = batch / 'meta.json'
    frozen = {}
    if saved.is_file():
        metadata = read_json(saved)
        if metadata.get('runner_kind') != 'swebench_local/v1':
            raise BenchmarkError('Refusing a batch owned by another runner')
        frozen = metadata['experiment']
    needed = [key for key in MODEL_SETTINGS if key not in frozen and
              (override if key == 'model' and override is not None else config.get(key)) is None]
    defaults = model_defaults() if needed else {}
    result = {}
    for key in MODEL_SETTINGS:
        explicit = override if key == 'model' and override is not None else config.get(key)
        if key in frozen:
            if explicit is not None and explicit != frozen[key]:
                raise BenchmarkError(f'Batch {key} is fixed at {frozen[key]}; use a new batch ID for different settings')
            result[key] = frozen[key]
        else:
            result[key] = explicit if explicit is not None else defaults[key]
        if not isinstance(result[key], str) or not result[key]:
            raise BenchmarkError(f'{key} must be a nonempty string')
    return result


def jobs(config):
    for case_id in config['case_ids']:
        identifier(case_id)
        for repeat in range(1, config['repeat'] + 1):
            for mode in config['modes']:
                mode = {'id': mode} if isinstance(mode, str) else mode
                if mode['id'] not in MODES:
                    raise BenchmarkError(f'Unsupported mode: {mode["id"]}')
                yield {'case_id': case_id, 'repeat': repeat, 'mode': mode, 'key': f'{case_id}/{mode["id"]}/repeat-{repeat}'}


def fingerprint_helper(workspace):
    path = workspace / '.swe-bench/fingerprint'
    path.write_text('''#!/usr/bin/env python3
import hashlib
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
names = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=root).split(b"\\0")
digest = hashlib.sha256()
for name in sorted(set(names)):
    if not name:
        continue
    path = root / name.decode()
    if path.is_file():
        digest.update(name + b"\\0" + path.read_bytes() + b"\\0")
print(digest.hexdigest())
''', encoding='utf-8')
    path.chmod(0o755)


def run_job(batch, job, config, *, force=False, model=None, home=None, control=None):
    repeat = batch / job['key']
    control = control or RunControl(repeat)
    lock_path = batch / '.run-locks' / (job['key'] + '.lock')
    with lock(lock_path, blocking=True, cancel_check=control.check) as fd:
        check_cancel(control.check)
        saved = finished_record(repeat)
        if saved is not None and not force:
            control.bind(saved['run_id'])
            return {'key': job['key'], 'status': 'skipped', 'run_id': saved['run_id']}
        previous = optional_json(repeat / 'result.json')
        recovery = not force and previous and previous.get('status') == 'incomplete' and previous.get('phase') == 'freeze' and previous.get('turn')
        evidence, runtime, workspace = repeat / 'evidences', repeat / '.runtime', repeat / 'workspace'
        if recovery:
            control.bind(previous['run_id'])
            result = previous
        else:
            if repeat.exists():
                shutil.rmtree(repeat)
            check_cancel(control.check)
            repeat.mkdir(parents=True)
            (repeat / '.generation').write_text(control.run_id)
            control.bind()
            result = {'schema_version': 'swebench.run/v1', 'runner_kind': 'swebench_local/v1',
                      'run_id': control.run_id, 'case_id': job['case_id'], 'mode': job['mode']['id'], 'repeat': job['repeat'],
                      'status': 'running', 'phase': 'prepare', 'started_at': utc(), 'backend': 'local',
                      'execution_profile': EXECUTION_PROFILE, 'task_instruction': instruction_record()}
            write_json(repeat / 'result.json', result)
            event(batch / 'run-events.jsonl', 'run.started', key=job['key'], run_id=control.run_id)

        def persist(path, value):
            control.check()
            write_json(path, value)
            control.check()

        try:
            if recovery:
                from run_scripts.runner.candidate import recover
                result = recover(repeat, lock_fds=(fd,), cancel_check=control.check)
                check_cancel(control.check)
                event(batch / 'run-events.jsonl', 'run.recovered', key=job['key'], phase='freeze', run_id=result['run_id'])
                return {'key': job['key'], 'status': result['status'], 'run_id': result['run_id']}
            case_id = job['case_id']
            row = read_json(ROOT / 'cases' / (case_id + '.json'))
            result.update(base_commit=row['base_commit'], source_sha256=object_hash(row))
            check_cancel(control.check)
            shutil.copytree(ROOT / 'benchmark_cases' / case_id, repeat / 'case_snapshot')
            persist(repeat / 'case_snapshot/evaluation/raw_case.json', row)
            environment = read_json(repeat / 'case_snapshot/environment.json')
            validation = valid_record(case_id)
            if not validation:
                raise BenchmarkError(f'Case has no valid local baseline/reference validation: {case_id}')
            requirements_text = (ROOT / validation['requirements_freeze']).read_text(encoding='utf-8')
            requirements = [line for line in requirements_text.splitlines() if line and not line.startswith(('#', '-e ')) and '@ file:' not in line]
            check_cancel(control.check)
            (repeat / 'case_snapshot/evaluation/requirements.lock').write_text('\n'.join(requirements) + '\n')
            persist(repeat / 'case_snapshot/evaluation/local-validation.json', validation)
            persist(repeat / 'result.json', result)
            prefix = runtime / 'env'
            prepare(row, environment, workspace, prefix, evidence / 'setup', requirements=requirements,
                    lock_fds=(fd,), cancel_check=control.check)
            check_cancel(control.check)
            result['source_base_commit'] = row['base_commit']
            result['base_commit'] = local_base(workspace, row)
            public_helper(workspace, prefix, environment)
            fingerprint_helper(workspace)
            env, settings = model_home(runtime, prefix, model or config.get('model'), home.get('home') if home else None,
                                       settings=config)
            check_cancel(control.check)
            result.update(phase='model', model=settings, home_id=home.get('id') if home else 'default')
            persist(repeat / 'result.json', result)
            task = (repeat / 'case_snapshot/task.md').read_text(encoding='utf-8')
            if result['base_commit'] != row['base_commit']:
                task += f'\nThe source is the official archive at {row["base_commit"]}; local Git baseline {result["base_commit"]} records this exact downloaded source snapshot for diffs.\n'
            task = prepare_model_task(task)
            persist(evidence / 'messages.json', [{'order': 1, 'sent_at': utc(), 'text': task}])
            def call(argv, name, prompt=None):
                record = run_logged(argv, workspace, evidence / 'commands' / name, env=env, text=prompt,
                                    check=False, timeout=config.get('model_timeout_seconds'), lock_fds=(fd,),
                                    cancel_check=control.check)
                control.check()
                event(evidence / 'commands.jsonl', 'command.finished', **record)
                return record
            turn = execute(job['mode']['id'], task, workspace, runtime, call, command=job['mode'].get('command'))
            check_cancel(control.check)
            from run_scripts.runner.candidate import source_fingerprint, freeze
            result.update(turn=turn, phase='freeze', source_fingerprint=source_fingerprint(workspace, cancel_check=control.check))
            persist(repeat / 'result.json', result)
            result['candidate'] = freeze(repeat, result, env=env, lock_fds=(fd,), cancel_check=control.check)
            check_cancel(control.check)
            if (runtime / 'final.md').is_file():
                shutil.copyfile(runtime / 'final.md', evidence / 'final.md')
            archive(runtime, evidence, cancel_check=control.check)
            check_cancel(control.check)
            result.update(status='finished' if turn['status'] == 'success' and turn['exit_code'] == 0 else 'finished_with_errors',
                          phase='finished', ended_at=utc())
            persist(repeat / 'result.json', result)
            persist(repeat / 'finished.json', {'run_id': result['run_id'], 'status': result['status'], 'ended_at': result['ended_at']})
            check_cancel(control.check)
        except Exception as error:
            result.update(status='incomplete', ended_at=utc(), error=str(error))
            if isinstance(error, RunDirectoryRemoved) or control.removed():
                result['status'] = 'removed'
            else:
                try:
                    archive(runtime, evidence, cancel_check=control.check)
                except Exception as archive_error:
                    result['archive_error'] = str(archive_error)
                if control.removed():
                    result['status'] = 'removed'
                else:
                    try:
                        control.check()
                        (repeat / 'finished.json').unlink(missing_ok=True)
                        persist(repeat / 'result.json', result)
                        persist(repeat / 'error.json', {'phase': result['phase'], 'error': str(error),
                                                      'archive_error': result.get('archive_error')})
                    except RunDirectoryRemoved:
                        result['status'] = 'removed'
        if control.removed():
            result['status'] = 'removed'
        event(batch / 'run-events.jsonl', 'run.ended', key=job['key'], run_id=result['run_id'], status=result['status'])
        print(f'[run] {job["key"]}: {result["status"]}', flush=True)
        return {'key': job['key'], 'status': result['status'], 'run_id': result['run_id']}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog='常用方式：只传实验目录或 experiment.json；批次及执行设置从配置读取。')
    parser.add_argument('experiment', type=Path, help='实验目录或 experiment.json 文件')
    parser.add_argument('batch_id', nargs='?', help='兼容旧命令的批次 ID 覆盖；默认读取配置 batch_id')
    overrides = parser.add_argument_group('可选的命令行覆盖（常规设置写实验配置）')
    overrides.add_argument('--dry-run', action='store_true', default=None, help='临时覆盖配置 dry_run，预览运行计划')
    overrides.add_argument('--validate', action='store_true', default=None, help='覆盖配置 validate')
    overrides.add_argument('--postprocess', action='store_true', default=None, help='覆盖配置 postprocess')
    overrides.add_argument('--force', action='store_true', default=None, help='覆盖配置 force')
    overrides.add_argument('--model', help='覆盖配置 model')
    overrides.add_argument('--case', action='append', dest='cases', help='只选择本次执行的 case，不修改批次计划，可重复')
    overrides.add_argument('--mode', action='append', dest='modes', help='只选择本次执行的模式，不修改批次计划，可重复')
    args = parser.parse_args()
    config = resolve_execution_config(read_experiment(args.experiment), args, selection=False)
    batch = batch_path(config['batch_id'])
    full_plan = list(jobs(config))
    planned = select_jobs(full_plan, args)
    if config['dry_run']:
        check_batch_plan(config, batch)
        config.update(resolve_model_settings(config, batch, args.model))
        settings = {key: config[key] for key in ('validate', 'postprocess', 'force', 'home_concurrency',
                    'collection_concurrency', 'trae_homes', *MODEL_SETTINGS)}
        print(json.dumps({'experiment_id': config['experiment_id'], 'batch_id': config['batch_id'],
                          'execution_settings': settings, 'backend': 'local', 'planned_runs': len(planned),
                          'batch_planned_runs': len(full_plan),
                          'runs': [{**job, 'locally_validated': bool(valid_record(job['case_id']))} for job in planned]}, indent=2))
        return 0
    STOP.clear()
    concurrency = config['home_concurrency']
    batch.mkdir(parents=True, exist_ok=True)
    with stop_signals(), lock(batch / '.runner.lock'):
        previous = check_batch_plan(config, batch) or {}
        config.update(resolve_model_settings(config, batch, args.model))
        metadata = {**previous, 'runner_kind': 'swebench_local/v1', 'experiment_id': config['experiment_id'],
                    'batch_id': config['batch_id'], 'pid': os.getpid(), 'runner_instance': str(uuid.uuid4()),
                    'execution_profile': EXECUTION_PROFILE,
                    'task_instruction': instruction_record(),
                    'started_at': previous.get('started_at', utc()), 'runner_started_at': utc(),
                    'resume_count': previous.get('resume_count', -1) + 1,
                    'status': 'running', 'phase': 'validation', 'experiment': config, 'backend': 'local',
                    'planned_runs': len(full_plan), 'selected_runs': len(planned), 'plan_sha256': object_hash(plan_inputs(config))}
        for name in ('ended_at', 'error', 'postprocess', 'invalid_runs', 'missing_scores'):
            metadata.pop(name, None)
        write_json(batch / 'meta.json', metadata)
        homes = [home for home in config['trae_homes'] if not home['disabled']]
        completed, skipped, seen = {}, set(), {}
        pending, collected, evaluated = [], [], []
        order = {job['key']: index for index, job in enumerate(planned)}

        def requeue(job):
            completed.pop(job['key'], None)
            skipped.discard(job['key'])
            seen.pop(job['key'], None)
            event(batch / 'run-events.jsonl', 'run.requeued', key=job['key'], reason='run_directory_deleted_or_replaced')
            return job

        def deleted_runs():
            return [requeue(job) for job in planned if job['key'] in seen
                    and directory_identity(batch / job['key']) != seen[job['key']]]

        def schedule(queue):
            active, occupancy = {}, {home['id']: 0 for home in homes}
            heartbeat = 0
            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                while active or (queue and not STOP.is_set()):
                    for future in list(active):
                        job, home, control = active[future]
                        if control.removed():
                            control.canceled.set()
                        if not future.done():
                            continue
                        active.pop(future)
                        occupancy[home['id']] -= 1
                        try:
                            row = future.result()
                        except Exception as error:
                            row = {'key': job['key'], 'status': 'failed', 'error': str(error)}
                        if row['status'] == 'removed' or control.removed():
                            if not STOP.is_set():
                                queue.append(requeue(job))
                        else:
                            completed[job['key']] = row
                            seen[job['key']] = directory_identity(batch / job['key'])
                    if not STOP.is_set():
                        queue.extend(deleted_runs())
                    active_cases = {job['case_id'] for job, home, control in active.values()}
                    queue.sort(key=lambda job: (job['case_id'] not in active_cases, order[job['key']]))
                    while queue and not STOP.is_set():
                        home = next((home for home in homes if occupancy[home['id']] < home['concurrency']), None)
                        if home is None:
                            break
                        job = queue.pop(0)
                        control = RunControl(batch / job['key'])
                        occupancy[home['id']] += 1
                        future = executor.submit(run_job, batch, job, config, force=config['force'],
                                                 model=args.model, home=home, control=control)
                        active[future] = (job, home, control)
                    if time.monotonic() - heartbeat >= 30:
                        metadata.update(completed=len(completed), skipped=len(skipped), running=len(active), queued=len(queue))
                        write_json(batch / 'meta.json', metadata)
                        print(f'[batch] running={len(active)} queued={len(queue)} completed={len(completed)} skipped={len(skipped)}', flush=True)
                        heartbeat = time.monotonic()
                    if active or queue:
                        time.sleep(0.5)

        try:
            for case_id in dict.fromkeys(job['case_id'] for job in planned):
                check_cancel()
                if config['validate']:
                    validate(case_id)
                if not valid_record(case_id):
                    raise BenchmarkError(f'Local validation required before model execution: {case_id}')
            for job in planned:
                if not config['force'] and finished_record(batch / job['key']) is not None:
                    skipped.add(job['key'])
                    seen[job['key']] = directory_identity(batch / job['key'])
                else:
                    pending.append(job)
            filters = {}
            if args.cases:
                filters['cases'] = args.cases
            if args.modes:
                filters['modes'] = args.modes
            while not STOP.is_set():
                pending.extend(deleted_runs())
                if pending:
                    metadata['phase'] = 'model'
                    write_json(batch / 'meta.json', metadata)
                    schedule(pending)
                if STOP.is_set():
                    break
                metadata['model_finished_at'] = utc()
                if not config['postprocess']:
                    pending.extend(deleted_runs())
                    if pending:
                        continue
                    break
                from run_scripts.collector.collect import collect_batch
                from run_scripts.evaluator.evaluate import evaluate_batch
                metadata['phase'] = 'collecting'
                write_json(batch / 'meta.json', metadata)
                collected = collect_batch(batch, concurrency=config['collection_concurrency'], **filters)
                pending.extend(deleted_runs())
                if pending:
                    continue
                check_cancel()
                metadata['phase'] = 'evaluating'
                write_json(batch / 'meta.json', metadata)
                evaluated = evaluate_batch(batch, **filters)
                pending.extend(deleted_runs())
                if pending:
                    continue
                metadata['postprocess'] = {
                    'collection_failed': sum(row['status'] == 'failed' for row in collected),
                    'evaluation_failed': sum(row['status'] == 'failed' for row in evaluated), 'ended_at': utc()}
                break
        except RunInterrupted:
            STOP.set()
        except Exception as error:
            metadata['error'] = str(error)
            print(f'[batch] failed: {error}', file=sys.stderr, flush=True)
        invalid = [{'key': job['key'], 'error': problem} for job in planned
                   if (problem := finish_problem(batch / job['key'])) is not None]
        missing_scores = [job['key'] for job in planned if config['postprocess'] and score_record(batch / job['key']) is None]
        postprocess_failed = any(row['status'] == 'failed' for row in [*collected, *evaluated])
        failed_keys = {row['key'] for row in invalid} | set(missing_scores) | {
            key for key, row in completed.items() if row['status'] not in {'finished', 'skipped'}}
        failed = len(failed_keys) or int(bool(metadata.get('error') or postprocess_failed))
        all_finished = all(finished_record(batch / job['key']) is not None for job in full_plan)
        status = 'interrupted' if STOP.is_set() else 'failed' if invalid or missing_scores or metadata.get('error') or postprocess_failed else 'finished' if all_finished else 'partial'
        metadata.update(status=status, phase='finished', ended_at=utc(), completed=len(completed), skipped=len(skipped),
                        failed=failed, running=0, queued=sum(finished_record(batch / job['key']) is None for job in full_plan),
                        invalid_runs=invalid, missing_scores=missing_scores)
        write_json(batch / 'meta.json', metadata)
        return 1 if failed or STOP.is_set() else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BenchmarkError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
