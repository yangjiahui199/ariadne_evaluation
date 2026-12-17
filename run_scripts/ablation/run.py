#!/usr/bin/env python3
"""Run independent Ariadne ablations for each case, mode and repeat."""

import argparse
import asyncio
from contextlib import asynccontextmanager, contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import stat
import sys
import uuid

# This runner and every helper live in the ablation package. Nothing imports
# the effectiveness runner; the two implementations are maintained separately.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

RUN_SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = RUN_SCRIPTS.parent
DEPENDS = RUN_SCRIPTS / 'depends'
WORKFLOW_DEPENDENCY = 'dev-flow-ablation/.ariadne'
WORKFLOW_SPACE = 'dev_flow_ablation'
MODE_SETTINGS = {
    'ariadne_full': dict(workflow_installed=True, objective_runtime_enabled=True, context_exposure='full'),
    'ariadne_no_objective_completion': dict(workflow_installed=True, objective_runtime_enabled=False, context_exposure='full'),
    'ariadne_summary_only_context': dict(workflow_installed=True, objective_runtime_enabled=True, context_exposure='summary_only'),
    'ariadne_skill_only': dict(workflow_installed=False, objective_runtime_enabled=True, context_exposure='full'),
}
MODES = set(MODE_SETTINGS)
RUNNER_KIND = 'ariadne_ablation'
FINISHED = 'finished.json'
DIRECTORY_GENERATION = '.benchmark-generation'
PROCESS_GUARD = Path(__file__).with_name('process_guard.py').resolve()
PROGRESS_INTERVAL = 30
RESCAN_INTERVAL = 30
HOME_POOL_INTERVAL = 30
CPU_LAUNCH_INTERVAL = 5 * 60
CLEANUP_WAIT_SECONDS = 30
CURRENT_JOB = ContextVar('current_job', default=None)
ID = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]*')
HOME_LIMIT_ERROR = re.compile(
    r'too[\s_-]+many[\s_-]+requests?\b|rate[\s_-]*limit(?:ed|ing|[\s_-]*exceeded)?\b|'
    r'(?:insufficient|exceeded|exhausted)[\s_-]+quota\b|'
    r'quota[\s_-]+(?:exceeded|exhausted|limit|reached)\b|resource[\s_-]+exhausted\b|'
    r'(?:HTTP(?:/\d(?:\.\d)?)?\s*|status(?:[\s_-]*code)?[\s:=]+)429\b|'
    r'请求过多|请求频率.{0,8}(?:限制|超限)|(?:配额|额度).{0,8}(?:不足|耗尽|用尽|超限)', re.I)
ARCHIVE_EXCLUDES = {'.git', '.trae', '.ariadne', '.claude', '.codex', '.code_flow',
                    '.dev_sim_data', 'artifacts', 'coverage.out', '.pytest_cache', '__pycache__', 'build', 'dist'}


class RunError(Exception):
    pass


class BatchBusy(RunError):
    pass


def require(condition, message):
    if not condition:
        raise RunError(message)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


@dataclass
class ActiveJob:
    stage: str
    label: str
    path: Path
    started: float
    step: str = 'prepare'
    log: Path | None = None
    child: dict | None = None
    output_stamp: tuple | None = None


class BatchProgress:
    def __init__(self, stage, batch, total, concurrency, home_pool=None):
        self.stage = stage
        self.batch = batch
        self.total = total
        self.concurrency = concurrency
        self.home_pool = home_pool
        self.active = {}
        self.done = 0

    async def __aenter__(self):
        self.started = asyncio.get_running_loop().time()
        self.task = asyncio.create_task(self.heartbeat())
        capacity = f'homes={self.home_pool.status()}' if self.home_pool else f'concurrency={self.concurrency}'
        print(f'[{self.stage}] batch={self.batch} queued={self.total} {capacity}', flush=True)
        return self

    async def __aexit__(self, *_exc):
        self.task.cancel()
        with suppress(asyncio.CancelledError):
            await self.task

    @contextmanager
    def job(self, label, path):
        job = ActiveJob(self.stage, label, path, asyncio.get_running_loop().time())
        self.active[label] = job
        token = CURRENT_JOB.set(job)
        print(f'[{self.stage}] start {label} path={path}', flush=True)
        try:
            yield job
        except asyncio.CancelledError:
            print(f'[{self.stage}] interrupted {label}; see {job.log or job.path}', flush=True)
            raise
        finally:
            CURRENT_JOB.reset(token)
            del self.active[label]
            self.done += 1

    async def heartbeat(self):
        while True:
            await asyncio.sleep(PROGRESS_INTERVAL)
            now = asyncio.get_running_loop().time()
            pending = self.total - self.done - len(self.active)
            oldest = sorted(self.active.values(), key=lambda job: job.started)[:3]
            details = '; '.join(f'{job.label} {job.step} elapsed={int(now-job.started)}s log={job.log or job.path}'
                                for job in oldest)
            print(f'[{self.stage}] heartbeat elapsed={int(now-self.started)}s done={self.done}/{self.total} '
                  f'active={len(self.active)} pending={pending}'
                  + (f' homes={self.home_pool.status()}' if self.home_pool else '')
                  + (f' | {details}' if details else ''), flush=True)


def progress_step(step, log=None):
    job = CURRENT_JOB.get()
    if job is not None:
        job.step = step
        job.log = log
        print(f'[{job.stage}] {job.label} {step}' + (f' log={log}' if log else ''), flush=True)


def obj(path):
    def pairs(entries):
        result = dict(entries)
        require(len(entries) == len(result), f'{path}: duplicate keys')
        return result

    def invalid(value):
        raise RunError(f'{path}: invalid JSON constant {value}')

    result = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs, parse_constant=invalid)
    require(isinstance(result, dict), f'{path}: expected JSON object')
    return result


def write_json(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    os.replace(temp, path)


def append_json(path, value):
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')


def rollout_session_id(path):
    # The persisted rollout identifies its own TRAE thread, not its parent.
    with path.open(encoding='utf-8', errors='replace') as stream:
        for _, line in zip(range(12), stream):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get('type') == 'session_meta' and isinstance(row.get('payload'), dict):
                sid = row['payload'].get('id')
                return sid if isinstance(sid, str) and sid else None
    return None


def identifier(value, name):
    require(isinstance(value, str) and ID.fullmatch(value) is not None, f'invalid {name}: {value!r}')
    return value


def positive(value, name):
    require(type(value) is int and value > 0, f'{name} must be a positive integer')
    return value


def vector(value, name, *, empty=False):
    require(isinstance(value, list) and (empty or value) and all(isinstance(a, str) and '\0' not in a for a in value),
            f'{name} must be an argv array')
    return value


def contained(root, name):
    require(isinstance(name, str) and not Path(name).is_absolute(), f'invalid case-relative path: {name!r}')
    path = root / name
    require(path.resolve().is_relative_to(root.resolve()), f'path escapes {root}: {name!r}')
    return path


def directory(path):
    require(not path.is_symlink(), f'refusing symlink directory: {path}')
    path.mkdir(exist_ok=True)
    return path


def ordered(rows, label):
    require(isinstance(rows, list) and rows and all(isinstance(r, dict) and type(r.get('order')) is int for r in rows),
            f'{label} must have ordered entries')
    rows = sorted(rows, key=lambda r: r['order'])
    require([r['order'] for r in rows] == list(range(1, len(rows)+1)), f'{label}: order must be consecutive from 1')
    return rows


def copy_tree(src, dest):
    shutil.copytree(src, dest, symlinks=True)


def digest_path(path):
    """Hash names, types, permissions and file contents without following links."""
    digest = hashlib.sha256()
    children = sorted(path.rglob('*')) if path.is_dir() and not path.is_symlink() else []
    for entry in (path, *children):
        if entry.is_symlink():
            content = ('link', os.readlink(entry))
        elif entry.is_dir():
            content = ('dir', None)
        elif entry.is_file():
            with entry.open('rb') as stream:
                content = ('file', hashlib.file_digest(stream, 'sha256').hexdigest())
        else:
            raise RunError(f'unsupported file in fingerprint: {entry}')
        row = [entry.relative_to(path).as_posix(), entry.lstat().st_mode & 0o7777, *content]
        digest.update(json.dumps(row, ensure_ascii=True).encode() + b'\n')
    return digest.hexdigest()


def process_info(pid):
    try:
        fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return fields[0], int(fields[2]), int(fields[3]), fields[19]
    except (OSError, IndexError, ValueError):
        return None


def process_start(pid):
    info = process_info(pid)
    return None if info is None else 'zombie' if info[0] in {'Z', 'X'} else info[3]


def group_alive(record):
    # Each command is started as its own session and process group. An exited
    # leader does not imply the rest of that session's process group is dead.
    pid = record.get('pid')
    if type(pid) is not int or pid <= 1:
        return False
    leader = process_info(pid)
    expected = record.get('pid_start')
    if leader is not None and expected not in (None, 'zombie', leader[3]):
        return False  # The leader PID was reused.
    for entry in Path('/proc').iterdir():
        if entry.name.isdecimal():
            info = process_info(entry.name)
            if info is not None and info[0] not in {'Z', 'X'} and info[1:3] == (pid, pid):
                return True
    return False


async def stop_guard(proc):
    if proc.returncode is None:
        print(f'[cleanup] stopping local subprocess tree via process guard PID {proc.pid}; '
              f'waiting up to {CLEANUP_WAIT_SECONDS}s', file=sys.stderr, flush=True)
        with suppress(ProcessLookupError):
            proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), CLEANUP_WAIT_SECONDS)
        except TimeoutError:
            # Never kill the process that owns and reaps the descendants. Its
            # inherited batch lock prevents a restart while cleanup is pending.
            print(f'[cleanup pending] process guard PID {proc.pid} is still cleaning up and owns the batch lock',
                  file=sys.stderr, flush=True)
        else:
            print(f'[cleanup] process guard PID {proc.pid} exited', file=sys.stderr, flush=True)


def alive(record):
    pid = record.get('pid')
    if type(pid) is not int or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    observed = process_start(pid)
    expected = record.get('pid_start')
    return observed != 'zombie' and (expected is None or observed is None or observed == expected)


def resolve_batch_dir(path):
    if not path.is_absolute():
        path = Path.cwd()/identifier(str(path), 'batch ID')
    return path.resolve(strict=True)


@contextmanager
def batch_signals(stage):
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    previous_int = signal.getsignal(signal.SIGINT)

    def report(name):
        print(f'[{stage}] received {name}; stopping batch and cleaning up local subprocesses',
              file=sys.stderr, flush=True)

    def on_int(signum, frame):
        if previous_int == signal.SIG_IGN:
            return
        loop.call_soon_threadsafe(report, 'Ctrl-C (SIGINT)')
        # Preserve asyncio.run's Ctrl-C handling and exit code.
        if callable(previous_int):
            previous_int(signum, frame)
        else:
            signal.default_int_handler(signum, frame)

    def on_term():
        report('SIGTERM')
        task.cancel()

    signal.signal(signal.SIGINT, on_int)
    loop.add_signal_handler(signal.SIGTERM, on_term)
    try:
        yield
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
        signal.signal(signal.SIGINT, previous_int)


def lock_fds(lock_fd):
    return (lock_fd,) if isinstance(lock_fd, int) else tuple(lock_fd)


def directory_stamp(path):
    try:
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode):
            return None
        marker = path/DIRECTORY_GENERATION
        generation = marker.read_text() if marker.is_file() and not marker.is_symlink() else None
        return info.st_dev, info.st_ino, generation
    except FileNotFoundError:
        return None


def mark_directory(path):
    marker = path/DIRECTORY_GENERATION
    require(not marker.is_symlink(), f'refusing symlink directory generation: {marker}')
    try:
        with marker.open('x') as stream:
            stream.write(uuid.uuid4().hex+'\n')
    except FileExistsError:
        pass
    return directory_stamp(path)


def role_running(batch, role):
    path = batch/f'.{role}.lock'
    if not path.exists():
        return False
    require(not path.is_symlink(), f'refusing symlink stage lock: {path}')
    with path.open('a') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


@contextmanager
def batch_lock(batch, role='run'):
    require(role in {'run', 'collect', 'score'}, f'unknown batch role: {role}')
    lockfile = batch / '.batch.lock'
    require(not lockfile.is_symlink(), f'refusing symlink lock: {lockfile}')
    with lockfile.open('a') as stream:
        try:
            # Keep old executors (which use an exclusive batch lock) separate.
            fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BatchBusy(f'batch is already running: {batch.name}') from exc
        stagefile = batch/f'.{role}.lock'
        require(not stagefile.is_symlink(), f'refusing symlink stage lock: {stagefile}')
        with stagefile.open('a') as stage:
            try:
                fcntl.flock(stage, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise BatchBusy(f'batch {role} is already running: {batch.name}') from exc
            if role == 'run':
                meta = batch / 'meta.json'
                require(not meta.is_symlink(), 'refusing symlink batch meta')
                if meta.exists():
                    previous = obj(meta)
                    if alive(previous):
                        raise BatchBusy(f'batch runner PID {previous["pid"]} is still active')
            yield stream.fileno(), stage.fileno()


@asynccontextmanager
async def execution_lock(batch, label, lock_fd):
    locks = directory(batch/'.run-locks')
    path = locks/(hashlib.sha256(label.encode()).hexdigest()+'.lock')
    require(not path.is_symlink(), f'refusing symlink execution lock: {path}')
    with path.open('a') as stream:
        waiting = False
        while True:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not waiting:
                    progress_step('wait for execution/collection/evaluation lock')
                    waiting = True
                await asyncio.sleep(0.1)
        # Closing our descriptor must not unlock a guard's inherited lease.
        yield (*lock_fds(lock_fd), stream.fileno())


@dataclass(frozen=True)
class Job:
    case_id: str
    case_dir: Path
    mode: dict
    repeat: int
    trae_home: dict | None = None

    @property
    def label(self):
        return f'{self.case_id}/{self.mode["id"]}/repeat-{self.repeat}'


class CasePriorityQueue:
    """Prefer related modes of an active case, then started cases and new cases."""

    def __init__(self, jobs, pending, previously_started=()):
        self.items = list(pending)
        self.case_order = {name: index for index, name in enumerate(dict.fromkeys(job.case_id for job in jobs))}
        self.mode_order = {name: index for index, name in enumerate(dict.fromkeys(job.mode['id'] for job in jobs))}
        self.started_labels = set(previously_started)
        self.started_cases = {job.case_id for job in jobs if job.label in self.started_labels}

    def __len__(self):
        return len(self.items)

    def append(self, item):
        self.items.append(item)

    def pop_next(self, active_cases=()):
        active_cases = set(active_cases)

        def priority(index):
            job = self.items[index][0]
            case_tier = 0 if job.case_id in active_cases else 1 if job.case_id in self.started_cases else 2
            return (case_tier, self.case_order[job.case_id], job.repeat,
                    job.label in self.started_labels, self.mode_order[job.mode['id']])

        index = min(range(len(self.items)), key=priority)
        item = self.items.pop(index)
        self.started_labels.add(item[0].label)
        self.started_cases.add(item[0].case_id)
        return item


def read_cpu_load_limit(config):
    limit = config.get('max_cpu_load')
    if isinstance(limit, str):
        match = re.fullmatch(r'(\d+(?:\.\d+)?|\.\d+)%', limit.strip())
        require(match is not None, 'max_cpu_load percentage must look like "80%"')
        percent = float(match[1])
        require(math.isfinite(percent) and 0 <= percent <= 100, 'max_cpu_load percentage must be between 0% and 100%')
        cpus = os.cpu_count()
        require(type(cpus) is int and cpus > 0, 'cannot determine host CPU count for max_cpu_load percentage')
        return cpus * percent / 100
    require(limit is None or (type(limit) in {int, float} and math.isfinite(limit) and limit >= 0),
            'max_cpu_load must be a finite nonnegative number, percentage string, or null')
    return limit


class CpuLaunchGate:
    """Space actual starts across every home, while live settings keep refreshing."""

    def __init__(self):
        self.next_check = 0
        self.pending = set()

    def ready(self, limit, now):
        return limit is None or (not self.pending and now >= self.next_check)

    def reserve(self, label):
        self.pending.add(label)

    async def wait_to_start(self, pool, label):
        loop = asyncio.get_running_loop()
        try:
            while True:
                now = loop.time()
                if pool.error is None:
                    limit = pool.max_cpu_load
                    if limit is None:
                        self.next_check = now + CPU_LAUNCH_INTERVAL
                        return
                    if now >= self.next_check:
                        self.next_check = now + CPU_LAUNCH_INTERVAL
                        try:
                            load = os.getloadavg()[0]
                            require(math.isfinite(load) and load >= 0, 'invalid CPU load reading')
                        except (OSError, RunError) as error:
                            print(f'[cpu-launch] wait {CPU_LAUNCH_INTERVAL}s: {error}', file=sys.stderr, flush=True)
                        else:
                            passed = load < limit
                            print(f'[cpu-launch] load1={load:.2f} max_cpu_load={limit} '
                                  f'{"start one" if passed else "wait"}; next check in {CPU_LAUNCH_INTERVAL}s', flush=True)
                            if passed:
                                return
                # Keep waits short so config edits and cancellation take effect.
                delay = HOME_POOL_INTERVAL if pool.error is not None else min(
                    HOME_POOL_INTERVAL, max(.01, self.next_check - loop.time()))
                await asyncio.sleep(delay)
        finally:
            self.pending.discard(label)


def read_home_pool(config):
    require('concurrency' not in config, 'remove global concurrency; configure trae_homes instead')
    rows = config.get('trae_homes')
    require(isinstance(rows, list), 'trae_homes must be a list')
    homes = []
    ids, paths = set(), set()
    for row in rows:
        require(isinstance(row, dict) and {'id', 'home', 'concurrency'} <= set(row)
                and set(row) <= {'id', 'home', 'concurrency', 'disabled'},
                'each trae_homes entry must contain id, home and concurrency; only disabled is optional')
        require(type(row.get('disabled', False)) is bool, 'home disabled must be boolean')
        name = identifier(row['id'], 'home id')
        require(isinstance(row['home'], str) and Path(row['home']).is_absolute(),
                'home must be an absolute directory')
        path = Path(row['home']).resolve()
        limit = row['concurrency']
        require(type(limit) is int and limit >= 0, 'home concurrency must be a nonnegative integer')
        require(name not in ids and str(path) not in paths, 'duplicate home id or home directory')
        ids.add(name)
        paths.add(str(path))
        if row.get('disabled', False):
            continue
        require(path.is_dir() and (path/'auth.json').is_file(), f'home has no auth.json: {path}')
        homes.append(dict(id=name, home=str(path), concurrency=limit))
    return homes


class HomePool:
    """Reserve one source home for the whole execution, including all turns."""

    def __init__(self, experiment_file):
        self.experiment_file = Path(experiment_file)
        config = obj(self.experiment_file)
        self.homes = read_home_pool(config)
        self.max_cpu_load = read_cpu_load_limit(config)
        self.held = {}
        self.error = None
        self.pending_disabled = set()

    def persist_disabled(self):
        if not self.pending_disabled:
            return
        # A separate lock survives atomic replacement and serializes runners
        # sharing this experiment. Always modify the latest file contents.
        with self.experiment_file.with_suffix('.home-pool.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            config = obj(self.experiment_file)
            rows = config.get('trae_homes')
            require(isinstance(rows, list), 'trae_homes must be a list')
            changed = False
            for row in rows:
                require(isinstance(row, dict) and isinstance(row.get('home'), str), 'invalid home entry')
                if str(Path(row['home']).resolve()) in self.pending_disabled and row.get('disabled') is not True:
                    row['disabled'] = True
                    changed = True
            if changed:
                write_json(self.experiment_file, config)
            self.pending_disabled.clear()

    def disable(self, home):
        path = home['home']
        self.pending_disabled.add(path)
        self.homes = [entry for entry in self.homes if entry['home'] != path]
        try:
            self.persist_disabled()
        except (RunError, OSError, ValueError, KeyError, TypeError) as error:
            print(f'[home-pool] disabled {home["id"]} in memory; will retry saving: {error}',
                  file=sys.stderr, flush=True)
            return False
        print(f'[home-pool] disabled {home["id"]}: {path}; set disabled=false to restore', flush=True)
        return True

    def refresh(self):
        try:
            self.persist_disabled()
            config = obj(self.experiment_file)
            homes = read_home_pool(config)
            max_cpu_load = read_cpu_load_limit(config)
        except (RunError, OSError, ValueError, KeyError, TypeError) as error:
            message = str(error)
            if message != self.error:
                print(f'[home-pool] pause dispatch: {message}', file=sys.stderr, flush=True)
            self.error = message
            self.homes = []
            return
        if homes != self.homes or max_cpu_load != self.max_cpu_load or self.error is not None:
            print(f'[home-pool] refreshed: {json.dumps(homes, ensure_ascii=False)} max_cpu_load={max_cpu_load}', flush=True)
        self.homes = homes
        self.max_cpu_load = max_cpu_load
        self.error = None

    def counts(self):
        counts = {}
        for home in self.held.values():
            path = home['home']
            counts[path] = counts.get(path, 0) + 1
        return counts

    def available(self):
        counts = self.counts()
        eligible = [(index, home) for index, home in enumerate(self.homes)
                    if counts.get(home['home'], 0) < home['concurrency']]
        if not eligible:
            return None
        return min(eligible, key=lambda item: (counts.get(item[1]['home'], 0) / item[1]['concurrency'],
                                              item[0]))[1].copy()

    def reserve(self, label, home):
        require(label not in self.held, f'home already reserved for {label}')
        self.held[label] = home.copy()

    def release(self, label):
        self.held.pop(label, None)

    def status(self):
        counts = self.counts()
        rows = [f"{home['id']}:{counts.get(home['home'], 0)}/{home['concurrency']}" for home in self.homes]
        known = {home['home'] for home in self.homes}
        removed = {home['home']: home['id'] for home in self.held.values() if home['home'] not in known}
        rows.extend(f'{name}:{counts[path]}/removed' for path, name in removed.items())
        return ','.join(rows) or 'paused'

def plan(exp):
    config = obj(exp / 'experiment.json')
    identifier(config['experiment_id'], 'experiment_id')
    require(isinstance(config['description'], str) and config['description'].strip(), 'description is required')
    repeats = positive(config['repeat'], 'repeat')
    read_home_pool(config)
    read_cpu_load_limit(config)
    ids = vector(config['case_ids'], 'case_ids')
    modes = config['modes']
    require(isinstance(modes, list) and modes and all(isinstance(m, dict) for m in modes), 'modes must contain objects')
    mid = [identifier(m['id'], 'mode id') for m in modes]
    require(len(set(ids)) == len(ids) and len(set(mid)) == len(mid) and set(mid) <= MODES, 'duplicate case/mode or unsupported mode')
    baseline = config.get('git_baseline', True)
    require(type(baseline) is bool, 'experiment git_baseline must be boolean')
    for mode in modes:
        require('timeout_seconds' not in mode, 'remove mode timeout_seconds: experiments have no execution deadline')
        require(set(mode) <= {'id','command','git_baseline'}, 'unknown ablation mode option; all modes use Ariadne')
        if 'command' in mode:
            vector(mode['command'], 'command')
            controlled = {'--no-objective-runtime', '--summary-only-context', '--project-root',
                          '--ariadne-home', '--session-id', '--router', '--json', '--'}
            require(not any(arg.split('=', 1)[0] in controlled for arg in mode['command']),
                    'command is a CLI prefix; startup settings must come from the selected ablation mode')
        require(type(mode.get('git_baseline', baseline)) is bool, 'mode git_baseline must be boolean')
    modes = [{'git_baseline': baseline, **mode} for mode in modes]
    jobs = []
    for cid in ids:
        identifier(cid, 'case id')
        path = ROOT / 'benchmark_cases' / cid
        require(path.is_dir() and not path.is_symlink(), f'no such case: {cid}')
        case = obj(path / 'case.json')
        require(case['case_id'] == cid, f'case id mismatch: {path}')
        ordered(case['messages'], 'messages')
        ordered(case['setups'], 'setups')
        jobs.extend(Job(cid, path, mode, r) for r in range(1, repeats+1) for mode in modes)
    return config, jobs


async def command(argv, cwd, env, logs, childfile, lock_fd, prompt=None):
    logs.parent.mkdir(parents=True, exist_ok=True)
    stdout, stderr = logs.with_suffix('.stdout'), logs.with_suffix('.stderr')
    guard_report = logs.with_suffix('.guard.json')
    guard_report.unlink(missing_ok=True)
    cleanup_report = logs.with_suffix('.cleanup.json')
    cleanup_report.unlink(missing_ok=True)
    progress_step(f'launch {logs.name}', stdout)
    with stdout.open('wb') as out, stderr.open('wb') as err:
        spawn = asyncio.create_task(asyncio.create_subprocess_exec(
            sys.executable, '-B', str(PROCESS_GUARD), str(os.getpid()), str(guard_report), *argv,
            cwd=cwd, env=env, stdin=asyncio.subprocess.PIPE if prompt is not None else asyncio.subprocess.DEVNULL,
            stdout=out, stderr=err, start_new_session=True, pass_fds=lock_fds(lock_fd),
        ))
        try:
            proc = await asyncio.shield(spawn)
        except asyncio.CancelledError:
            # Don't lose the PID if SIGINT/SIGTERM lands during subprocess creation.
            proc = await spawn
            await stop_guard(proc)
            raise
        record = {'pid': proc.pid, 'pid_start': process_start(proc.pid), 'kind': 'process_guard'}
        active_job = CURRENT_JOB.get()
        if active_job is not None:
            active_job.child = record
        try:
            write_json(childfile, record)
            await proc.communicate(prompt.encode('utf-8') if prompt is not None else None)
            if guard_report.is_file():
                raise RunError(f'{obj(guard_report)["error"]}; see {stderr}')
        except BaseException:
            await stop_guard(proc)
            raise
        finally:
            if proc.returncode is not None and not group_alive(record):
                childfile.unlink(missing_ok=True)
                if active_job is not None:
                    active_job.child = None
    progress_step(f'exit {logs.name} code={proc.returncode}', stdout)
    return proc.returncode, stdout


async def setup_workspace(snapshot, case, workspace, call):
    for step in ordered(case['setups'], 'setups'):
        op, typ, order = step['operate'], step['type'], step['order']
        if op == 'run_in_workdir':
            require(typ == 'command' and workspace.is_dir(), 'command setup requires an initialized workspace')
            code, _ = await call(vector(step['argv'], 'setup argv'), f'setup-{order:02d}')
            require(code == 0, f'setup command {order} exited {code}')
            continue
        source = contained(snapshot, step['path'])
        require((typ == 'directory' and source.is_dir()) or (typ == 'file' and source.is_file()), f'invalid setup source: {source}')
        if op == 'copy_as_workdir':
            require(order == 1 and typ == 'directory', 'the first setup must copy a directory as workdir')
            copy_tree(source, workspace)
        elif op == 'copy_into_workdir':
            require(workspace.is_dir(), 'copy_into_workdir needs an initialized workspace')
            dest = workspace / source.name
            require(not dest.exists() and not dest.is_symlink(), f'setup would overwrite {dest}')
            if typ == 'directory':
                copy_tree(source, dest)
            else:
                shutil.copy2(source, dest, follow_symlinks=False)
        else:
            raise RunError(f'unsupported setup operation: {op}')
    require(workspace.is_dir(), 'no workdir created by setup')


def install_mode(mode, workspace):
    settings = MODE_SETTINGS[mode['id']]
    if settings['workflow_installed']:
        copy_tree(DEPENDS/WORKFLOW_DEPENDENCY, workspace/'.ariadne')
        installed = workspace/'.ariadne'
        dependency = WORKFLOW_DEPENDENCY
    else:
        # Reject contaminated initial material instead of removing case files.
        for path in (workspace/'.ariadne/nodes', workspace/'.ariadne/routers', workspace/'.trae/skills/dev-flow'):
            require(not path.exists() and not path.is_symlink(), f'skill-only setup already contains a workflow: {path}')
        name = 'dev-sim'
        skills = workspace/'.trae/skills'
        require(skills.resolve().is_relative_to(workspace.resolve()), 'skill path outside workspace')
        skills.mkdir(parents=True, exist_ok=True)
        copy_tree(DEPENDS/name, skills/name)
        installed = skills/name
        dependency = name
    return dict(settings, dependency=dependency, dependency_source=str(DEPENDS/dependency),
                installed_path=str(installed.relative_to(workspace)), installed_tree_sha256=digest_path(installed),
                **({'workflow_space': WORKFLOW_SPACE} if settings['workflow_installed'] else {}))


def model_env(runtime, home=None):
    env = os.environ.copy()
    shared = Path(env.get('TRAE_HOME') or Path.home()/'.trae').expanduser().resolve()
    original = Path(home['home']) if home is not None else Path(env.get('TRAECLI_HOME') or shared/'cli').expanduser().resolve()
    cli = original if home is not None else runtime/'trae-cli'
    if home is not None:
        require((original/'auth.json').is_file(), f'home has no auth.json: {original}')
        for key in ('TRAECLI_BYTECLOUD_ACCESS_KEY_ID', 'TRAECLI_BYTECLOUD_SECRET_ACCESS_KEY',
                    'TRAECLI_BYTECLOUD_BEARER', 'TRAECLI_BYTECLOUD_JWT'):
            env.pop(key, None)
    # The execution runners use the selected home directly. The no-home call
    # retains the existing private environment used by shared postprocessing.
    if home is None:
        cli.mkdir(mode=0o700)
        if (original/'auth.json').is_file():
            auth = cli/'auth.json'
            shutil.copyfile(original/'auth.json', auth)
            auth.chmod(0o600)
    for key in ('ARIADNE_SESSION_ID', 'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR',
                'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES'):
        env.pop(key, None)
    env.update(TRAE_HOME=str(shared), TRAECLI_HOME=str(cli), ARIADNE_HOME=str(runtime/'ariadne'), PYTHONUNBUFFERED='1')
    return env


def snapshot_workspace(workspace, target):
    def ignore(_folder, names):
        return [n for n in names if n in ARCHIVE_EXCLUDES or n.startswith(('.venv','venv-')) or n.endswith(('.pyc','.so'))]
    shutil.copytree(workspace, target, symlinks=True, ignore=ignore)
    return digest_path(target)


def message_input(snapshot, row):
    typ = row['type']
    task_file = contained(snapshot, row['path']) if typ == 'file' else None
    text = task_file.read_text(encoding='utf-8') if task_file else row.get('task') if typ == 'text' else None
    require(isinstance(text, str) and text.strip(), f'invalid message {row["order"]}')
    return text, task_file


def thread_ids(value):
    ids = set()
    if isinstance(value, dict):
        candidates = [value.get('agent_session_id')]
        if value.get('type') == 'thread.started':
            candidates.append(value.get('thread_id'))
        if value.get('coding_agent') == 'traex':
            candidates.append(value.get('session_id'))
        ids.update(sid for sid in candidates if isinstance(sid,str) and ID.fullmatch(sid))
        for child in value.values():
            ids.update(thread_ids(child))
    elif isinstance(value, list):
        for child in value:
            ids.update(thread_ids(child))
    return {sid for sid in ids if isinstance(sid,str) and ID.fullmatch(sid)}


def json_records(path):
    if path.suffix == '.json':
        try:
            yield json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):
            return
    else:
        with path.open(encoding='utf-8',errors='replace') as stream:
            for line in stream:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def recorded_trae_threads(runtime, workspace, evidence):
    ids = set()
    traces = set()
    for path in (evidence/'commands').glob('*.stdout'):
        for record in json_records(path):
            ids.update(thread_ids(record))
        with path.open(encoding='utf-8',errors='replace') as stream:
            for line in stream:
                if line.startswith('Logs: '):
                    trace = (workspace/line.removeprefix('Logs: ').strip()).resolve()
                    if trace.is_relative_to(workspace.resolve()) and trace.is_dir():
                        traces.add(trace)
    for root in (runtime/'ariadne/sessions', *traces):
        if root.is_dir():
            for path in root.rglob('*'):
                if path.is_file() and not path.is_symlink() and path.suffix in {'.json','.jsonl'}:
                    for record in json_records(path):
                        ids.update(thread_ids(record))
    ariadne_sessions = runtime/'ariadne/sessions'
    if ariadne_sessions.is_dir():
        # Execution manifests also carry the Ariadne product session ID.
        # It must not be treated as one of the underlying TRAE threads.
        ids.difference_update(path.name for path in ariadne_sessions.iterdir() if path.is_dir())
    return ids


def thread_state(home):
    databases = sorted((p for p in home.glob('state_*.sqlite') if re.fullmatch(r'state_\d+\.sqlite',p.name)),
                       key=lambda p:int(p.stem.split('_')[1]),reverse=True)
    for path in databases:
        connection = None
        try:
            connection = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=1)
            connection.execute('select id,rollout_path from threads limit 0')
            return connection
        except sqlite3.Error:
            if connection is not None:
                connection.close()
    return None


def rollout_files(sessions):
    if not sessions.is_dir():
        return
    for parent, directories, names in os.walk(sessions):
        directories[:] = [name for name in directories if not name.endswith('.artifacts')
                          and not (Path(parent)/name).is_symlink()]
        for name in names:
            if name.endswith('.jsonl'):
                path = Path(parent)/name
                if path.is_file() and not path.is_symlink():
                    yield path


def find_trae_rollouts(home, sid, connection=None):
    home = Path(home)
    sessions = (home/'sessions').resolve()
    own_connection = connection is None
    connection = thread_state(home) if own_connection else connection
    try:
        if connection is not None:
            row = connection.execute('select rollout_path from threads where id=?',(sid,)).fetchone()
            if row:
                path = Path(row[0])
                if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(sessions):
                    if rollout_session_id(path) == sid:
                        return [path]
        return [path for path in rollout_files(sessions)
                if sid in path.name and rollout_session_id(path) == sid]
    finally:
        if own_connection and connection is not None:
            connection.close()


def trae_session_family(home, roots):
    ids = set(roots)
    if not ids:
        return {}, []
    connection = thread_state(home)
    try:
        edges = None
        if connection is not None:
            try:
                edges = connection.execute('select parent_thread_id,child_thread_id from thread_spawn_edges').fetchall()
            except sqlite3.Error:
                pass
        if edges is None:
            edges = []
            for path in rollout_files(home/'sessions'):
                for _,record in zip(range(12),json_records(path)):
                    if isinstance(record,dict) and record.get('type') == 'session_meta':
                        payload = record.get('payload',{})
                        if not isinstance(payload,dict):
                            break
                        source = payload.get('source',{})
                        pending = [source]
                        while pending:
                            value = pending.pop()
                            if isinstance(value,dict):
                                if isinstance(value.get('parent_thread_id'),str):
                                    edges.append((value['parent_thread_id'],payload.get('id')))
                                pending.extend(value.values())
                            elif isinstance(value,list):
                                pending.extend(value)
                        break
        while True:
            children = {child for parent,child in edges if parent in ids
                        and isinstance(child,str) and ID.fullmatch(child)}
            if children <= ids:
                break
            ids.update(children)
        found, missing = {}, []
        for sid in sorted(ids):
            paths = find_trae_rollouts(home,sid,connection)
            if len(paths) == 1:
                found[sid] = paths[0]
            else:
                missing.append(sid)
        return found, missing
    finally:
        if connection is not None:
            connection.close()


def archive_trae_sessions(home, runtime, workspace, evidence):
    home = Path(home)
    roots = recorded_trae_threads(runtime,workspace,evidence)
    found, missing = trae_session_family(home,roots)
    source = (home/'sessions').resolve()
    destination = evidence/'trae/sessions'
    rows = []
    for sid,path in found.items():
        relative = path.resolve().relative_to(source)
        target = destination/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target)
        for companion in path.parent.glob(path.stem+'*.artifacts'):
            if companion.name != path.stem+'.artifacts' and not companion.name.startswith(path.stem+'_'):
                continue
            if companion.is_dir() and not companion.is_symlink():
                target_companion = destination/companion.relative_to(source)
                if not target_companion.exists():
                    copy_tree(companion,target_companion)
        rows.append(dict(session_id=sid,path=str(target.relative_to(evidence)),
                         root=sid in roots))
    (evidence/'trae').mkdir(exist_ok=True)
    write_json(evidence/'trae/session-index.json',dict(source_home=str(home),root_session_ids=sorted(roots),
               sessions=rows,missing_session_ids=missing,coverage='unknown' if missing else 'complete'))
    if missing:
        print(f'[archive] missing TRAE sessions: {", ".join(missing)}',file=sys.stderr,flush=True)


def archive_evidence(runtime, workspace, evidence, trae_home):
    for src, dest in (
        (runtime/'ariadne/sessions', evidence/'ariadne/sessions'),
        (workspace/'.dev_sim_data', evidence/'dev-sim-data'),
        (workspace/'artifacts/dev-flow', evidence/'dev-flow'),
    ):
        if src.is_dir() and not src.is_symlink():
            dest.parent.mkdir(parents=True, exist_ok=True)
            copy_tree(src, dest)
    archive_trae_sessions(trae_home,runtime,workspace,evidence)


def record_fixture(workspace, evidence, when):
    fixture = workspace/'.venv'
    if fixture.exists() or fixture.is_symlink():
        write_json(evidence/f'venv-{when}.json', {'path':'.venv','fingerprint_sha256':digest_path(fixture),'observed_at':utc()})


async def run_one(job, repeat, lock_fd):
    from run_scripts.ablation.adapters import make_adapter

    snapshot = repeat/'case_snapshot'
    copy_tree(job.case_dir, snapshot)
    case = obj(snapshot/'case.json')
    config = obj(contained(snapshot,case['evaluation']['scoring']))
    workspace = repeat/'workspace'
    evidence = repeat/'evidences'
    evidence.mkdir()
    runtime = repeat/'.runtime'
    runtime.mkdir(mode=0o700)
    childfile = repeat/'.child.json'
    started = utc()
    env = model_env(runtime, job.trae_home)
    write_json(evidence/'run-home.json', dict(home_id=job.trae_home['id'],
               source_home=job.trae_home['home'], trae_cli_home=env['TRAECLI_HOME']))
    # Still allow a .git in workspace, but never discover the benchmark repo.
    env['GIT_CEILING_DIRECTORIES'] = str(workspace.parent)
    messages = ordered(case['messages'], 'messages')
    multi_turn = len(messages) > 1
    observed = [dict(message_order=m['order'], sent_at=None, received_at=None, responded_at=None, turn_ended_at=None) for m in messages]
    snapshots = []
    result = 'incomplete'
    errors = []
    model_call = None

    async def call(argv, name, *, prompt=None):
        nonlocal model_call
        launch_argv = argv
        if name == 'ariadne-start' or re.fullmatch(r'turn-\d+', name):
            from run_scripts.ablation.isolate import command as isolated_command
            launch_argv = isolated_command(argv, repeat, ROOT, env, name=name, guard=PROCESS_GUARD)
            kind = 'codeflow' if job.mode['id'] == 'code_traex' else (
                'trae' if job.mode['id'] in {'native_traex', 'traex_skill'} else 'ariadne')
            model_call = dict(kind=kind, name=name, status=None, exit_code=None,
                              stdout=f'evidences/commands/{name}.stdout',
                              previous_records=model_record_paths(runtime) if kind == 'ariadne' else [])
        append_json(evidence/'commands.jsonl', {'name':name,'argv':argv,'launch_argv':launch_argv,
                                               'cwd':str(workspace),'started_at':utc()})
        code, output = await command(launch_argv, workspace, env, evidence/'commands'/name, childfile, lock_fd, prompt)
        if model_call is not None and model_call['name'] == name:
            model_call['exit_code'] = code
        append_json(evidence/'commands.jsonl', {'name':name,'exit_code':code,'finished_at':utc()})
        return code, output

    try:
        progress_step('prepare workspace')
        await setup_workspace(snapshot, case, workspace, call)
        record_fixture(workspace, evidence, 'before')
        if job.mode.get('git_baseline') and not (workspace/'.git').exists():
            for name, argv in (
                ('git-init',['git','init','-q']), ('git-add',['git','add','-A']),
                ('git-commit',['git','-c','user.name=Benchmark','-c','user.email=benchmark@localhost',
                               '-c','commit.gpgsign=false','-c','core.hooksPath=/dev/null','commit','--allow-empty','-qm','Benchmark baseline']),
            ):
                code, _ = await call(argv,name)
                require(code == 0, f'{name} exited {code}')
        progress_step(f'install mode {job.mode["id"]}')
        installation = install_mode(job.mode,workspace)
        write_json(evidence/'ablation.json', dict(schema_version='ariadne.ablation.v1', mode=job.mode['id'],
                   installed_at=utc(), allow_waiting_for_multi_turn=multi_turn, **installation))
        adapter = make_adapter(job.mode, workspace, evidence, runtime, call, trae_home=Path(env['TRAECLI_HOME']))
        await adapter.start()
        if model_call is not None:
            model_call['status'] = 'success'
        for msg, observed_msg in zip(messages, observed):
            model_call = None
            number = msg['order']
            text, task_file = message_input(snapshot, msg)
            observed_msg['sent_at'] = utc()
            if number > 1 and observed[number-2].get('status') == 'waiting':
                observed_msg['continued_after_waiting'] = True
            record = await adapter.send(number, text, task_file=task_file, allow_waiting=multi_turn)
            if model_call is not None:
                model_call['status'] = record.get('status') or 'incomplete'
            observed_msg.update(record)
            append_json(evidence/'turns.jsonl', observed_msg)
            waiting = multi_turn and record.get('status') == 'waiting' and record.get('cli_returned_at') is not None
            require(record.get('turn_ended_at') is not None or waiting,
                    record.get('reason','turn never reached a terminal result'))
            if record.get('status') != 'success' and not waiting:
                errors.append(f'message {number}: {record.get("status")}')
            if waiting and record.get('exit_code') != 0:
                errors.append(f'message {number}: waiting response with exit code {record.get("exit_code")}')
            for d in config['deliveries']:
                if max(d['message_orders']) == number:
                    delivery_id = identifier(d['delivery_id'],'delivery ID')
                    progress_step(f'snapshot {delivery_id}')
                    dst = evidence/'delivery-snapshots'/delivery_id
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    digest = snapshot_workspace(workspace,dst)
                    snapshots.append(dict(delivery_id=delivery_id, source_snapshot=None, archive_tree_sha256=digest,
                                          snapshot_at=record.get('turn_ended_at') or record['cli_returned_at'], archived_at=utc(),
                                          **({'boundary_event':'cli_returned_waiting'} if waiting else {}),
                                          path=str(dst.relative_to(repeat))))
        if observed[-1].get('status') == 'waiting':
            errors.append('last message remains waiting; no final terminal result')
        else:
            result = 'finished_with_errors' if errors else 'finished'
    except Exception as error:
        errors.append(str(error))
    finally:
        progress_step('archive evidence', evidence)
        if not childfile.exists():
            record_fixture(workspace,evidence,'after')
            archive_evidence(runtime,workspace,evidence,Path(env['TRAECLI_HOME']))
        write_json(evidence/'messages.json',observed)
        session_rows = []
        for path in sorted((evidence/'ariadne/sessions').glob('*/session.json')):
            session_rows.append({'session_id': path.parent.name, 'path': str(path.parent.relative_to(repeat))})
        session_index = evidence/'trae/session-index.json'
        if session_index.is_file():
            for row in obj(session_index)['sessions']:
                session_rows.append({'session_id':row['session_id'],
                                     'path':str((evidence/row['path']).relative_to(repeat))})
        write_json(evidence/'collect-input.json',{
            'case_root': str(snapshot),'run_dir':str(repeat),'workspace':str(workspace),
            'run':dict(run_id=repeat.parents[2].name+'/'+job.label,case_id=job.case_id,mode=job.mode['id'],repeat=job.repeat,
                       started_at=started,ended_at=utc(),status='finished' if result.startswith('finished') else 'failed'),
            'mode_description':f"{job.mode['id']}: {json.dumps(MODE_SETTINGS[job.mode['id']], ensure_ascii=False)}",
            'artifact_description':'运行日志、实际消息事件、候选快照与本次会话归档均保存在 evidences。ablation.json 记录依赖和预期设置；commands.jsonl 记录实际 CLI 调用与退出；cli-invocations.jsonl 记录 CLI 接受的参数、会话 ID 和响应证据，不声称读取 Runtime 内部设置。Completion 关闭须核验所有 start/submit 调用均带 --no-objective-runtime 且有被 CLI 接受的证据；其拦截指标为 not_applicable，计数为 null，不能报 0。archive_tree_sha256 为归档指纹，不替代运行时声明的源码快照。',
            'sources':[{'path':'evidences','description':'本次运行的原始命令、会话与交付证据'}],
            'sessions':session_rows,'delivery_snapshots':snapshots,
            'output_file':'collection/collected.json','verification_dir':'collection/verification',
        })
        write_json(repeat/'result.json', {'status':result,'errors':errors,'started_at':started,'ended_at':utc(),
                                        'model_call':model_call})
    if result.startswith('finished'):
        write_json(repeat/FINISHED, {'status':result,'ended_at':utc(),'case_id':job.case_id,'mode':job.mode['id'],'repeat':job.repeat})
    print(f'[{result}] {job.label}'+(f': {"; ".join(errors)}' if errors else ''),flush=True)
    return result == 'finished'


def restriction_errors(value, error_context=False):
    """Extract error fields, excluding prompts and successful model responses."""
    if isinstance(value, dict):
        kind = str(value.get('type', ''))
        failed = kind in {'error', 'turn.failed'} or value.get('status') in ('failed', 'error')
        for key, item in value.items():
            if key in {'argv', 'prompt', 'input', 'task'} or (key == 'response' and not error_context):
                continue
            context = error_context or key in {'error', 'errors', 'last_error', 'error_message', 'failure_reason'}
            context = context or (failed and key in {'message', 'reason', 'details', 'code', 'status_code', 'statusCode'})
            if context and key in {'code', 'status', 'status_code', 'statusCode', 'http_status'} and item in (429, '429'):
                yield 'HTTP 429'
            yield from restriction_errors(item, context)
    elif isinstance(value, list):
        for item in value:
            yield from restriction_errors(item, error_context)
    elif isinstance(value, str) and error_context:
        yield value


def model_record_paths(runtime):
    """Record identities only; historical result contents are never inspected."""
    sessions = runtime/'ariadne/sessions'
    patterns = ('*/attempts/*/attempt.json', '*/node_ai_traces/*/calls/*/call.json',
                '*/routing_traces/*/calls/*/call.json', '*/objective_traces/*/calls/*/call.json')
    return sorted(str(path.relative_to(runtime)) for pattern in patterns for path in sessions.glob(pattern)
                  if path.is_file() and not path.is_symlink())


def limit_evidence(repeat, value, path, line=None):
    for detail in restriction_errors(value):
        if match := HOME_LIMIT_ERROR.search(detail):
            return dict(reason=match.group(), evidence=str(path.relative_to(repeat)), line=line)
    return None


def last_model_error(records):
    """An explicit final result overrides all errors emitted before it."""
    terminal = error = None
    for line, record in records:
        if not isinstance(record, dict):
            continue
        kind = record.get('type')
        if kind in {'turn.completed', 'turn.failed'}:
            terminal = (line, record)
            error = None
        elif kind == 'error':
            error = (line, record)
    if terminal is not None:
        return terminal
    return error


def model_log_failure(repeat, stdout, stderr):
    final = last_model_error(restriction_records(stdout)) if stdout.is_file() else None
    if final is not None:
        line, record = final
        # Even an abnormal exit after turn.completed cannot revive an older error.
        return limit_evidence(repeat, record, stdout, line) if record.get('type') != 'turn.completed' else None
    if stderr.is_file():
        last = None
        for line, record in restriction_records(stderr):
            if record:
                last = (line, record)
        if last:
            return limit_evidence(repeat, last[1], stderr, last[0])
    return None


def home_restriction_failure(repeat):
    """Inspect only the final model invocation of this execution."""
    try:
        call = obj(repeat/'result.json').get('model_call')
        if not isinstance(call, dict) or call.get('status') == 'success':
            return None
        stdout = contained(repeat, call['stdout'])
        if call['kind'] == 'trae':
            return model_log_failure(repeat, stdout, stdout.with_suffix('.stderr'))
        if call['kind'] == 'codeflow':
            lines = stdout.read_text(encoding='utf-8', errors='replace').splitlines()
            traces = [line.removeprefix('Logs: ').strip() for line in lines if line.startswith('Logs: ')]
            nodes = [line.removeprefix('[start] ').strip() for line in lines if line.startswith('[start] ')]
            if not traces or not nodes:
                return None
            trace = (repeat/'workspace'/traces[-1]).resolve()
            require(trace.is_relative_to((repeat/'workspace').resolve()), 'CodeFlow trace path outside workspace')
            node = identifier(nodes[-1], 'CodeFlow node')
            return model_log_failure(repeat, trace/node/'events.jsonl', trace/node/'stderr.log')
        # Current CLI errors can precede any persisted model attempt.
        try:
            data = obj(stdout) if stdout.is_file() and stdout.stat().st_size else {}
        except (RunError, ValueError):
            data = {}
        result = data.get('result', {})
        current_error = data.get('error') or (result.get('error') if isinstance(result, dict) else None)
        if current_error:
            return limit_evidence(repeat, {'error':current_error}, stdout)
        runtime = repeat/'.runtime'
        previous = set(call.get('previous_records', []))
        current = []
        for relative in model_record_paths(runtime):
            if relative not in previous:
                path = runtime/relative
                record = obj(path)
                current.append((record.get('started_at', ''), relative, record, path))
        if not current:
            return model_log_failure(repeat, stdout, stdout.with_suffix('.stderr'))
        _, _, record, path = max(current, key=lambda item: item[:2])
        if path.name == 'attempt.json':
            handler = record.get('handler_result', {})
            if not isinstance(handler, dict) or handler.get('status') == 'success':
                return None
            for artifact in record.get('artifact_refs', []):
                if artifact.get('name') == 'stdout':
                    log = contained(path.parents[2], artifact.get('value'))
                    final = last_model_error(restriction_records(log)) if log.is_file() else None
                    if final:
                        return limit_evidence(repeat, final[1], log, final[0]) if final[1].get('type') != 'turn.completed' else None
            error = handler.get('error')
            if error:
                return limit_evidence(repeat, {'error':error}, path)
            # Handler artifacts describe this invocation, not the session history.
            for artifact in handler.get('artifacts', []):
                if artifact.get('name') == 'error':
                    return limit_evidence(repeat, {'error':artifact.get('value')}, path)
            return None
        response_path = path.with_name('response.json')
        response = obj(response_path)
        if response.get('status') == 'success':
            return None
        final = last_model_error((number, json.loads(line)) for number, line in
                                 enumerate(response.get('stdout', '').splitlines(), 1) if line.startswith('{'))
        if final:
            return limit_evidence(repeat, final[1], response_path, final[0]) if final[1].get('type') != 'turn.completed' else None
        return limit_evidence(repeat, {'error':response.get('error') or response.get('stderr')}, response_path)
    except (RunError, OSError, ValueError, KeyError, TypeError):
        return None


def restriction_records(path):
    with path.open(encoding='utf-8', errors='replace') as stream:
        if path.suffix in {'.json', '.stdout'}:
            try:
                yield None, json.load(stream)
                return
            except ValueError:
                if path.suffix == '.json':
                    return
                stream.seek(0)
        stderr = path.suffix == '.stderr' or path.name == 'stderr.log'
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except ValueError:
                record = {'error': line} if stderr or re.match(r'\s*(?:\[error\]|error\b)', line, re.I) else {}
            if stderr:
                record = {'error': record}
            yield number, record


def pending_jobs(batch,jobs):
    pending = []
    completed = []
    for job in jobs:
        parent = directory(directory(batch/job.case_id)/job.mode['id'])
        repeat = parent/f'repeat-{job.repeat}'
        require(not repeat.is_symlink(), f'refusing symlink repeat: {repeat}')
        if repeat.exists():
            require(repeat.is_dir(), f'not a repeat directory: {repeat}')
            marker = repeat/FINISHED
            require(not marker.is_symlink(), f'refusing symlink marker: {marker}')
            if marker.is_file():
                finished = obj(marker)
                require(finished.get('status') in {'finished','finished_with_errors'} and
                        (finished.get('case_id'),finished.get('mode'),finished.get('repeat')) ==
                        (job.case_id,job.mode['id'],job.repeat), f'invalid completion marker: {marker}')
                completed.append(finished['status'])
                print(f'[skip] {job.label} ({finished["status"]})',flush=True)
                continue
            child = repeat/'.child.json'
            require(not child.is_symlink(), f'refusing symlink child record: {child}')
            if child.is_file():
                owner = obj(child)
                if alive(owner) or group_alive(owner):
                    raise BatchBusy(f'previous child group is still active in {job.label}; leaving its workspace untouched')
        pending.append((job,repeat))
    return pending, completed


async def run_batch(experiment_file, jobs, batch, lock_fd):
    pool = HomePool(experiment_file)
    launch_gate = CpuLaunchGate()
    pending, completed = pending_jobs(batch,jobs)
    queued = {job.label for job, _ in pending}
    by_label = {job.label: job for job in jobs}
    completed_statuses = iter(completed)
    outcomes = {job.label: next(completed_statuses) == 'finished'
                for job in jobs if job.label not in queued}
    previously_started = set(outcomes)
    for job, repeat in pending:
        if any((repeat/name).is_file() and not (repeat/name).is_symlink()
               for name in (DIRECTORY_GENERATION, 'result.json')):
            previously_started.add(job.label)
    queue = CasePriorityQueue(jobs, pending, previously_started)
    generations = {label: mark_directory(batch/label) for label in outcomes}
    running = {}
    cleanup = {}
    new_successes = new_errors = started = reruns = 0
    events = batch/'run-events.jsonl'
    async with BatchProgress('run', batch, len(pending), 0, home_pool=pool) as progress:
        def event(kind, job, **extra):
            append_json(events, dict(event=kind, occurred_at=utc(), case_id=job.case_id,
                                    mode=job.mode['id'], repeat=job.repeat, label=job.label, **extra))

        def rescan():
            waiting_cleanup = False
            # Only ended executions are eligible; running and queued keys are
            # never inferred from missing files, even if a user deletes them.
            for label in list(outcomes):
                repeat = batch/label
                if repeat.is_symlink() or (repeat.exists() and directory_stamp(repeat) == generations[label]):
                    continue
                owner = cleanup.get(label)
                if owner and (alive(owner) or group_alive(owner)):
                    waiting_cleanup = True
                    continue
                job = by_label[label]
                previous_successful = outcomes.pop(label)
                generations.pop(label, None)
                cleanup.pop(label, None)
                queue.append((job, repeat))
                queued.add(label)
                progress.total += 1
                event('run.requeued', job, reason='ended_run_directory_deleted_or_replaced',
                      previous_successful=previous_successful)
                print(f'[rerun] {label}: ended run directory deleted or replaced; queued fresh execution', flush=True)
            return waiting_cleanup

        async def execute(job, repeat, attempt_id):
            error_message = None
            invoked = False
            generation = directory_stamp(repeat)
            with progress.job(job.label, repeat) as active_job:
                async with execution_lock(batch, job.label, lock_fd) as leased_fd:
                    if pool.max_cpu_load is not None:
                        progress_step('wait for CPU launch slot')
                    await launch_gate.wait_to_start(pool, job.label)
                    event('run.started', job, attempt_id=attempt_id,
                          home_id=job.trae_home['id'], source_home=job.trae_home['home'])
                    try:
                        parent = directory(directory(batch/job.case_id)/job.mode['id'])
                        require(repeat == parent/f'repeat-{job.repeat}' and not repeat.is_symlink(),
                                f'invalid repeat directory: {repeat}')
                        childfile = repeat/'.child.json'
                        if childfile.is_file():
                            owner = obj(childfile)
                            if alive(owner) or group_alive(owner):
                                active_job.child = owner
                                raise BatchBusy(f'previous child group is still active in {job.label}')
                        if repeat.exists():
                            progress_step('rebuild incomplete repeat')
                            shutil.rmtree(repeat)
                        repeat.mkdir()
                        generation = mark_directory(repeat)
                        invoked = True
                        successful = await run_one(job,repeat,leased_fd)
                    except Exception as error:
                        successful = False
                        error_message = str(error)
                        print(f'[incomplete] {job.label}: {error}',file=sys.stderr,flush=True)
                    if invoked and not successful:
                        restriction = home_restriction_failure(repeat)
                        if restriction:
                            persisted = pool.disable(job.trae_home)
                            event('home.disabled', job, attempt_id=attempt_id, home_id=job.trae_home['id'],
                                  source_home=job.trae_home['home'], persisted=persisted, **restriction)
                    event('run.ended', job, attempt_id=attempt_id, successful=successful, error=error_message,
                          home_id=job.trae_home['id'], source_home=job.trae_home['home'])
                    return successful, active_job.child, generation

        loop = asyncio.get_running_loop()
        next_scan = loop.time() + RESCAN_INTERVAL
        next_pool_refresh = loop.time() + HOME_POOL_INTERVAL
        waiting_cleanup = False
        try:
            while True:
                for label, task in list(running.items()):
                    if not task.done():
                        continue
                    successful, owner, generation = task.result()
                    del running[label]
                    outcomes[label] = successful
                    generations[label] = generation
                    if owner is not None:
                        cleanup[label] = owner
                    else:
                        pool.release(label)
                    if successful:
                        new_successes += 1
                    else:
                        new_errors += 1
                for label, owner in list(cleanup.items()):
                    if not (alive(owner) or group_alive(owner)):
                        pool.release(label)
                        del cleanup[label]
                if loop.time() >= next_pool_refresh:
                    pool.refresh()
                    next_pool_refresh = loop.time() + HOME_POOL_INTERVAL
                if loop.time() >= next_scan or (not running and not queue):
                    before = len(queue)
                    waiting_cleanup = rescan()
                    reruns += len(queue) - before
                    next_scan = loop.time() + RESCAN_INTERVAL
                while queue:
                    home = pool.available()
                    if home is None or not launch_gate.ready(pool.max_cpu_load, loop.time()):
                        break
                    active_cases = {by_label[label].case_id for label in running}
                    job, repeat = queue.pop_next(active_cases)
                    job = replace(job, trae_home=home)
                    pool.reserve(job.label, home)
                    launch_gate.reserve(job.label)
                    queued.remove(job.label)
                    started += 1
                    running[job.label] = asyncio.create_task(execute(job, repeat, uuid.uuid4().hex))
                if not running and not queue and not waiting_cleanup and not pool.held:
                    break
                deadlines = [next_scan, next_pool_refresh]
                if queue and pool.max_cpu_load is not None and not launch_gate.pending and pool.available() is not None:
                    deadlines.append(launch_gate.next_check)
                delay = max(0, min(deadlines) - loop.time())
                if running:
                    await asyncio.wait(running.values(), timeout=delay, return_when=asyncio.FIRST_COMPLETED)
                else:
                    await asyncio.sleep(delay)
        finally:
            # Propagate cancellation through command() so guards still clean
            # up model processes and retain the batch lock until they exit.
            for task in running.values():
                task.cancel()
            await asyncio.gather(*running.values(), return_exceptions=True)
    successes = sum(outcomes.values())
    return {'planned': len(jobs), 'started': started, 'skipped': len(completed), 'reruns': reruns,
            'new_successful': new_successes, 'new_errors': new_errors,
            'successful': successes, 'errors': len(outcomes) - successes}


async def supervised_batch(experiment_file, jobs, batch, fd):
    with batch_signals('run'):
        return await run_batch(experiment_file, jobs, batch, fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment_dir',type=Path,help='absolute directory containing experiment.json')
    parser.add_argument('batch_id')
    parser.add_argument('--batch-root', type=Path, default=Path.cwd(), help='parent of the batch directory (default: current directory)')
    parser.add_argument('--dry-run',action='store_true',help='validate input and display run keys without creating a batch')
    args = parser.parse_args(argv)
    try:
        require(args.experiment_dir.is_absolute(),'experiment directory must be absolute')
        batch_id = identifier(args.batch_id,'batch ID')
        experiment = args.experiment_dir.resolve()
        config, jobs = plan(experiment)
        if args.dry_run:
            print(json.dumps({'experiment_id':config['experiment_id'],'batch_id':batch_id,'trae_homes':read_home_pool(config),
                              'max_cpu_load':read_cpu_load_limit(config),
                              'planned':len(jobs),'runs':[job.label for job in jobs]},ensure_ascii=False,indent=2))
            return 0
        parent = args.batch_root.resolve()
        parent.mkdir(parents=True, exist_ok=True)
        batch = directory(parent/batch_id)
        with batch_lock(batch) as fd:
            meta_path = batch/'meta.json'
            previous = obj(meta_path) if meta_path.is_file() else {}
            require(previous.get('experiment_id',config['experiment_id']) == config['experiment_id'], 'batch belongs to another experiment')
            require(not previous or previous.get('runner_kind') == RUNNER_KIND, 'batch belongs to another runner')
            meta = {'runner_kind':RUNNER_KIND, 'experiment_id':config['experiment_id'],'experiment_dir':str(experiment),'batch_id':batch_id,
                    'pid':os.getpid(),'pid_start':process_start(os.getpid()),'started_at':utc(),'status':'running'}
            write_json(meta_path,meta)
            try:
                stats = asyncio.run(supervised_batch(experiment/'experiment.json',jobs,batch,fd))
                meta.update(stats,status='finished_with_errors' if stats['errors'] else 'finished')
                return 1 if stats['errors'] else 0
            except (KeyboardInterrupt, asyncio.CancelledError) as interrupted:
                meta['status'] = 'interrupted'
                return 130 if isinstance(interrupted, KeyboardInterrupt) else 143
            except BaseException:
                meta['status'] = 'failed'
                raise
            finally:
                meta['ended_at'] = utc()
                write_json(meta_path,meta)
    except BatchBusy as error:
        print(f'[busy] {error}',file=sys.stderr)
        return 75
    except (RunError, OSError, ValueError, KeyError, TypeError) as error:
        print(f'[error] {error}',file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.modules.setdefault('run_scripts.ablation.run', sys.modules[__name__])
    raise SystemExit(main())
