#!/usr/bin/env python3
"""Isolate one execution tree in a PID namespace, preserving command results."""

import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid


REQUIRED_PROGRAMS = ('unshare', 'mount', 'setpriv')
INNER_BOOTSTRAP = """import json, os, runpy, sys
with open(sys.argv[1], encoding='utf-8') as stream:
    spec = json.load(stream)
sys.argv = [spec['guard'], str(os.getppid()), spec['report'], *spec['launch_argv']]
runpy.run_path(spec['guard'], run_name='__main__')
"""


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    temporary.replace(path)


def read_children(pid):
    try:
        return [int(p) for p in Path(f'/proc/{pid}/task/{pid}/children').read_text().split()]
    except (OSError, ValueError):
        return []


def start_ticks(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def command(argv, repeat, repository, env, *, name=None, guard=None):
    if sys.platform != 'linux':
        raise RuntimeError('benchmark PID isolation requires Linux')
    for program in REQUIRED_PROGRAMS:
        if shutil.which(program) is None:
            raise RuntimeError(f'benchmark execution isolation requires {program}')
    # Old live runners call the four-argument interface. Keep their
    # existing mount-only launch until the runner itself is restarted.
    if name is None:
        return [shutil.which('unshare'), '--mount', '--fork', '--kill-child=SIGKILL',
                sys.executable, '-B', str(Path(__file__).resolve()),
                str(repeat), str(repository), '--', *argv]
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', name):
        raise RuntimeError('invalid isolated command name')
    guard = Path(guard or Path(__file__).with_name('process_guard.py')).resolve()
    return [sys.executable, '-B', str(Path(__file__).resolve()), 'launch',
            str(Path(repeat).resolve()), str(Path(repository).resolve()), name, str(guard), '--', *argv]


def reap_orphans():
    # PID 1 owns any descendants orphaned if the inner guard was killed.
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid:
            continue
        for child in read_children(os.getpid()):
            try:
                os.kill(child, signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(0.05)


def archive_abandoned_interaction_locks(spec):
    # Called only after all command descendants have been reaped. Each repeat
    # owns its Ariadne home exclusively; a lock left here cannot have a live
    # owner. Preserve it as evidence before a later namespace reuses its PID.
    repeat = Path(spec['repeat'])
    sessions = repeat/'.runtime/ariadne/sessions'
    if not sessions.resolve().is_relative_to(repeat.resolve()):
        raise RuntimeError('Ariadne sessions escaped the private repeat directory')
    archived = []
    for lock in sessions.glob('*/.interaction.lock'):
        if lock.is_symlink() or not lock.is_dir() or not lock.resolve().is_relative_to(sessions.resolve()):
            continue
        destination = Path(spec['report']).with_name(
            Path(spec['report']).stem.removesuffix('.guard')+'.abandoned-locks')/lock.parent.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        lock.rename(destination)
        archived.append({'original':str(lock), 'archive':str(destination)})
    return archived


def namespace_init(spec_path):
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    namespace = os.readlink('/proc/self/ns/pid')
    if os.getpid() != 1 or namespace == spec['host_pid_namespace']:
        raise RuntimeError('execution did not enter a new PID namespace')
    child = None
    stopped = None

    def forward(signum, _frame):
        nonlocal stopped
        stopped = signum
        if child is not None and child.poll() is None:
            child.send_signal(signum)

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, forward)
    try:
        prepare_environment(spec)
        if stopped is not None:
            code = -stopped
        else:
            # The original guard is an ordinary process, not PID 1. It keeps
            # its existing grace, subreaper, exit-code and interruption rules.
            child = subprocess.Popen([sys.executable, '-B', '-c', INNER_BOOTSTRAP, str(spec_path)],
                                     close_fds=True, start_new_session=True)
            # A signal can arrive before Popen returns and child is assigned.
            # Replay that pending stop now that the guard can receive it.
            if stopped is not None:
                forward(stopped, None)
            code = child.wait()
        reap_orphans()
        abandoned_locks = archive_abandoned_interaction_locks(spec)
        for report in (Path(spec['cleanup_report']), Path(spec['report'])):
            if report.is_file():
                value = json.loads(report.read_text(encoding='utf-8'))
                value['pid_scope'] = 'pid_namespace'
                value['pid_namespace'] = namespace
                for process in value.get('processes', []):
                    process['namespace_pid'] = process['pid']
                write_json(report, value)
        write_json(spec['result'], {'returncode':code, 'pid_namespace':namespace,
                                   'uid':os.getuid(), 'gid':os.getgid(),
                                   'abandoned_interaction_locks':abandoned_locks,
                                   'finished_at':datetime.now(timezone.utc).isoformat()})
        return 0
    except BaseException as error:
        if child is not None and child.poll() is None:
            child.kill()
            child.wait()
        reap_orphans()
        write_json(spec['report'], {'error':f'PID namespace supervision failed: {error}'})
        write_json(spec['result'], {'returncode':125, 'pid_namespace':namespace,
                                   'error':str(error)})
        return 0


def propagate(code):
    if code < 0:
        signum = -code
        if signum not in (signal.SIGKILL, signal.SIGSTOP):
            signal.signal(signum, signal.SIG_DFL)
        os.kill(os.getpid(), signum)
        return 128+signum
    return code


def launch(args):
    argv = args.argv[1:] if args.argv[:1] == ['--'] else args.argv
    if not argv:
        raise RuntimeError('missing isolated execution command')
    repeat = args.repeat.resolve()
    control = repeat/'.runtime/pid-isolation'/uuid.uuid4().hex
    control.mkdir(parents=True, mode=0o700)
    evidence = repeat/'evidences/commands'
    evidence.mkdir(parents=True, exist_ok=True)
    profile_path = evidence/(args.name+'.pid-isolation.json')
    report = evidence/(args.name+'.guard.json')
    cleanup = evidence/(args.name+'.cleanup.json')
    spec_path, result_path = control/'command.json', control/'result.json'
    namespace = os.readlink('/proc/self/ns/pid')
    spec = {'repeat':str(repeat), 'repository':str(args.repository.resolve()),
            'guard':str(args.guard.resolve()), 'argv':argv, 'launch_argv':model_argv(argv),
            'report':str(report), 'cleanup_report':str(cleanup), 'result':str(result_path),
            'host_pid_namespace':namespace}
    write_json(spec_path, spec)
    spec_path.chmod(0o600)
    ns_argv = [shutil.which('unshare'), '--mount', '--pid', '--fork', '--mount-proc',
               '--kill-child=SIGKILL', sys.executable, '-B', str(Path(__file__).resolve()),
               'namespace-init', str(spec_path)]
    profile = {'schema_version':'benchmark.pid-isolation.v1', 'status':'starting',
               'host_launcher_pid':os.getpid(), 'host_guard_pid':os.getppid(),
               'host_pid_namespace':namespace, 'uid':os.getuid(), 'gid':os.getgid(),
               'namespace_argv':ns_argv, 'started_at':datetime.now(timezone.utc).isoformat()}
    write_json(profile_path, profile)
    parent = os.getpid()

    def die_with_parent():
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), 'cannot protect namespace parent lifetime')
        if os.getppid() != parent:
            os.kill(os.getpid(), signal.SIGKILL)

    process = None
    stopped = None

    def forward(signum, _frame):
        nonlocal stopped
        stopped = signum
        if process is None:
            return
        pid = profile.get('host_namespace_init_pid')
        if (pid and start_ticks(pid) == profile.get('host_namespace_init_start')
                and process.poll() is None):
            try:
                os.kill(pid, signum)
                return
            except ProcessLookupError:
                pass
        if process.poll() is None:
            process.send_signal(signum)

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, forward)
    try:
        process = subprocess.Popen(ns_argv, close_fds=True, preexec_fn=die_with_parent)
        if stopped is not None:
            forward(stopped, None)
        profile['host_unshare_pid'] = process.pid
        while process.poll() is None:
            if 'host_namespace_init_pid' not in profile:
                for pid in read_children(process.pid):
                    try:
                        current = os.readlink(f'/proc/{pid}/ns/pid')
                    except OSError:
                        continue
                    if current != namespace:
                        profile.update(status='running', pid_namespace=current,
                                       host_namespace_init_pid=pid, host_namespace_init_start=start_ticks(pid))
                        write_json(profile_path, profile)
                        break
            time.sleep(0.05)
        if result_path.is_file():
            result = json.loads(result_path.read_text(encoding='utf-8'))
            code = result['returncode']
            if type(code) is not int or result.get('pid_namespace') == namespace:
                raise RuntimeError('invalid PID namespace termination result')
            profile.update(result)
        elif process.returncode:
            code = process.returncode
        else:
            raise RuntimeError('PID namespace exited without a verified command result')
        if stopped is not None:
            code = -stopped
        profile.update(status='finished' if code == 0 else 'failed', returncode=code,
                       finished_at=datetime.now(timezone.utc).isoformat())
        write_json(profile_path, profile)
        return propagate(code)
    except Exception as error:
        profile.update(status='failed', returncode=125, error=str(error),
                       finished_at=datetime.now(timezone.utc).isoformat())
        write_json(profile_path, profile)
        write_json(report, {'error':f'PID isolation launcher failed: {error}'})
        return 125
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()


def main():
    if sys.argv[1:2] == ['namespace-init']:
        return namespace_init(Path(sys.argv[2]))
    if sys.argv[1:2] != ['launch']:
        return legacy_main()
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['launch'])
    parser.add_argument('repeat', type=Path)
    parser.add_argument('repository', type=Path)
    parser.add_argument('name')
    parser.add_argument('guard', type=Path)
    parser.add_argument('argv', nargs=argparse.REMAINDER)
    return launch(parser.parse_args())


def model_argv(argv):
    return ['setpriv', '--no-new-privs', '--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all', '--', *argv]

def legacy_main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repeat', type=Path)
    parser.add_argument('repository', type=Path)
    parser.add_argument('argv', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    argv = args.argv[1:] if args.argv[:1] == ['--'] else args.argv
    if not argv:
        parser.error('missing execution command')
    prepare_environment({'repeat':str(args.repeat), 'repository':str(args.repository), 'argv':argv})
    os.execvp('setpriv', ['setpriv', '--no-new-privs', '--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all', '--', *argv])


def prepare_environment(spec):
    repeat, repository = Path(spec['repeat']).resolve(), Path(spec['repository']).resolve()
    argv = spec['argv']
    temporary = repeat/'.runtime/tmp'
    temporary.mkdir(parents=True, exist_ok=True)
    mount = shutil.which('mount')
    def run(*values):
        subprocess.run([mount, *map(str, values)], check=True)
    def pin(path):
        return os.open(path, os.O_PATH | os.O_DIRECTORY)
    def bind(fd, target):
        target.mkdir(parents=True, exist_ok=True)
        run('--no-canonicalize', '--bind', f'/proc/{os.getpid()}/fd/{fd}', target)
    run('--make-rprivate', '/')
    run_fd, tmp_fd = pin(repeat), pin(temporary)
    # Explicit executable/account paths in /tmp are supported for custom
    # backends. Shared generic /tmp filenames still live in the private mount.
    preserve = set()
    for value in [*argv, *[os.environ.get(k, '') for k in ('TRAE_HOME', 'TRAECLI_HOME')],
                  *os.environ.get('PATH', '').split(os.pathsep)]:
        path = Path(value)
        if path.is_absolute() and len(path.parts) > 2 and path.parts[1] == 'tmp':
            parent = Path('/tmp')/path.parts[2]
            if parent.is_dir() and not parent.is_relative_to(repeat):
                preserve.add(parent)
    pinned = [(path, pin(path)) for path in sorted(preserve)]
    bind(tmp_fd, Path('/tmp'))
    for path, fd in pinned:
        bind(fd, path)
    hidden = {repeat.parents[3], repository/'run_scripts/batches'}
    # Hide sibling cases/modes/repeats, then restore only this run at its
    # original absolute path so persisted tool paths remain meaningful.
    for path in sorted(hidden, key=lambda p: len(p.parts)):
        if path.is_dir():
            run('-t', 'tmpfs', '-o', 'mode=755', 'benchmark-hidden', path)
    bind(run_fd, repeat)
    for path in (repeat/'case_snapshot/evaluation', repeat/'collection', repeat/'evaluation',
                 repository/'benchmark_cases', repository/'run_scripts/repair-audits', repository/'.git'):
        if path.is_dir():
            run('-t', 'tmpfs', '-o', 'mode=755', 'benchmark-hidden', path)
    os.chdir(repeat/'workspace')
    for fd in [run_fd, tmp_fd, *[fd for _, fd in pinned]]:
        os.close(fd)


if __name__ == '__main__':
    raise SystemExit(main())
