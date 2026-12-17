"""Shared utilities owned by this local benchmark only."""

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'local_runtime'
STOP = threading.Event()


class BenchmarkError(RuntimeError):
    pass


class LockBusy(BenchmarkError):
    pass


class RunInterrupted(BenchmarkError):
    pass


class RunDirectoryRemoved(RunInterrupted):
    pass


def check_cancel(cancel_check=None):
    if cancel_check is not None:
        cancel_check()
    if STOP.is_set():
        raise RunInterrupted('Benchmark interrupted')


@contextmanager
def stop_signals():
    previous = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, lambda signum, frame: STOP.set())
    try:
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def utc():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', value):
        raise BenchmarkError(f'Invalid identifier: {value!r}')
    return value


def inside(path):
    path = Path(path).resolve()
    if not path.is_relative_to(ROOT):
        raise BenchmarkError(f'Output path is outside this benchmark: {path}')
    return path


def read_json(path):
    with Path(path).open(encoding='utf-8') as stream:
        return json.load(stream)


def write_json(path, value):
    path = inside(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f'.tmp-{os.getpid()}-{threading.get_ident()}')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(temporary, path)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def object_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def event(event_path, kind, **fields):
    event_path = inside(event_path)
    event_path.parent.mkdir(parents=True, exist_ok=True)
    with event_path.open('a', encoding='utf-8') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.write(json.dumps({'type': kind, 'at': utc(), **fields}, ensure_ascii=False) + '\n')
        stream.flush()


@contextmanager
def lock(path, *, blocking=False, cancel_check=None):
    path = inside(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+') as stream:
        while True:
            check_cancel(cancel_check)
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as error:
                if not blocking:
                    raise LockBusy(f'Another process holds the lock: {path}') from error
                STOP.wait(0.1)
        yield stream.fileno()


def lock_held(path):
    """Inspect an existing lock without creating files or changing its owner."""
    try:
        with Path(path).open('rb') as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
    except FileNotFoundError:
        pass
    return False


def runner_running(batch, metadata=None):
    metadata = metadata or read_batch_meta(batch)
    if metadata.get('status') != 'running':
        return False
    if metadata.get('runner_instance'):
        return lock_held(Path(batch) / '.runner.lock')
    # Older batches did not record the runner lifecycle. Keep them readable.
    pid = metadata.get('pid')
    return Path(f'/proc/{pid}').exists() if pid else True


def base_env(temporary):
    temporary = inside(temporary)
    temporary.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for key in list(env):
        if key.startswith('GIT_') or key in {'ARIADNE_SESSION_ID', 'VIRTUAL_ENV', 'PYTHONPATH', 'PYTHONHOME'}:
            env.pop(key, None)
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1',
               TMPDIR=str(temporary), TMP=str(temporary), TEMP=str(temporary),
               UV_CACHE_DIR=str(RUNTIME / 'uv-cache'),
               UV_PYTHON_INSTALL_DIR=str(RUNTIME / 'pythons'), UV_NO_CONFIG='1',
               PIP_CACHE_DIR=str(RUNTIME / 'pip-cache'), PIP_CONFIG_FILE='/dev/null',
               PIP_DISABLE_PIP_VERSION_CHECK='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
               MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1', MPLBACKEND='Agg',
               NPY_NUM_BUILD_JOBS='1', MAX_JOBS='1', CMAKE_BUILD_PARALLEL_LEVEL='1', MAKEFLAGS='-j1')
    return env


def run_logged(argv, cwd, prefix, *, env=None, text=None, check=True, timeout=None, lock_fds=(), cancel_check=None):
    """Supervise one command tree, preserve raw logs, and record its actual exit."""
    check_cancel(cancel_check)
    cwd, prefix = inside(cwd), inside(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    stdout, stderr = prefix.with_suffix('.stdout'), prefix.with_suffix('.stderr')
    report = prefix.with_suffix('.guard.json')
    command = [str(arg) for arg in argv]
    started = utc()
    record = {'argv': command, 'cwd': str(cwd), 'started_at': started,
              'stdout': str(stdout.relative_to(ROOT)), 'stderr': str(stderr.relative_to(ROOT))}
    write_json(prefix.with_suffix('.command.json'), record)
    guarded = [sys.executable, '-B', str(ROOT / 'run_scripts/runner/process_guard.py'),
               str(os.getpid()), str(report), *command]
    timed_out, interrupted = False, None
    deadline = time.monotonic() + timeout if timeout else None
    with stdout.open('wb') as out, stderr.open('wb') as err:
        check_cancel(cancel_check)
        process = subprocess.Popen(guarded, cwd=cwd, env=env or base_env(prefix.parent / 'tmp'),
                                   stdin=subprocess.PIPE if text is not None else subprocess.DEVNULL,
                                   stdout=out, stderr=err, pass_fds=tuple(lock_fds))
        first = True
        while True:
            try:
                check_cancel(cancel_check)
            except RunInterrupted as error:
                interrupted = error
            timed_out = bool(deadline and time.monotonic() >= deadline)
            if interrupted is not None or timed_out:
                if process.poll() is None:
                    process.send_signal(signal.SIGTERM)
                process.communicate()
                break
            try:
                process.communicate(input=text.encode() if first and text is not None else None, timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                first = False
    record.update(ended_at=utc(), exit_code=process.returncode, timed_out=timed_out)
    # A removed repeat must not be recreated by a late command receipt.
    if cancel_check is not None:
        cancel_check()
    if interrupted is not None:
        record['interrupted'] = str(interrupted)
    write_json(prefix.with_suffix('.command.json'), record)
    if interrupted is not None:
        raise interrupted
    check_cancel(cancel_check)
    if check and (process.returncode != 0 or timed_out):
        tail = stderr.read_text(encoding='utf-8', errors='replace')[-1800:]
        raise BenchmarkError(f'Command failed ({process.returncode}): {command[0]}; {stderr}\n{tail}')
    return record


def case_ids():
    return (ROOT / 'instance_ids.txt').read_text(encoding='utf-8').splitlines()


def experiment_path(value):
    """Locate an experiment file from a file or directory argument."""
    value = Path(value).expanduser()
    candidates = [value] if value.is_absolute() else [value, ROOT / value]
    for path in candidates:
        candidate = path / 'experiment.json' if path.is_dir() else path
        if candidate.is_file() and candidate.suffix == '.json':
            return candidate.resolve()
    raise BenchmarkError(f'Experiment configuration is missing: {value}')


def read_experiment(value):
    path = experiment_path(value)
    try:
        config = read_json(path)
    except (OSError, ValueError) as error:
        raise BenchmarkError(f'Cannot read experiment configuration: {path}: {error}') from error
    if not isinstance(config, dict) or not isinstance(config.get('experiment_id'), str) or not config['experiment_id']:
        raise BenchmarkError(f'Experiment configuration has no valid experiment_id: {path}')
    return config


def batch_path(value):
    path = Path(value).expanduser()
    candidates = [path] if path.is_absolute() else [path, ROOT / path]
    for candidate in candidates:
        if candidate.is_dir() and (candidate / 'meta.json').is_file():
            return inside(candidate)
        if (candidate.is_file() and candidate.suffix == '.json') or (candidate.is_dir() and (candidate / 'experiment.json').is_file() and not (candidate / 'meta.json').is_file()):
            config = read_experiment(candidate)
            value = config.get('batch_id', config['experiment_id'])
            if not isinstance(value, str) or not value:
                raise BenchmarkError('Experiment has no valid batch identity')
            path = Path(value).expanduser()
            break
    if not path.is_absolute():
        path = ROOT / 'run_scripts/batches' / identifier(str(path))
    return inside(path)


def read_batch_meta(value):
    batch = batch_path(value)
    path = batch / 'meta.json'
    if not path.is_file():
        raise BenchmarkError(f'No local benchmark batch at {batch}; run the experiment first')
    try:
        metadata = read_json(path)
    except (OSError, ValueError) as error:
        raise BenchmarkError(f'Cannot read batch metadata: {path}: {error}') from error
    if not isinstance(metadata, dict) or metadata.get('runner_kind') != 'swebench_local/v1':
        raise BenchmarkError('Batch belongs to a different runner')
    return metadata


def repeats(batch):
    batch = batch_path(batch)
    config = read_batch_meta(batch)['experiment']
    return [batch / identifier(cid) / identifier(mode if isinstance(mode, str) else mode['id']) / f'repeat-{number}'
            for cid in config['case_ids'] for mode in config['modes'] for number in range(1, config['repeat'] + 1)]
