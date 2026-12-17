#!/usr/bin/env python3
"""Own and reap one local command tree, even if the batch process disappears."""

import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


CHILDREN = Path('/proc/thread-self/children')
POLL = 0.1
EXIT_GRACE = 60


def become_subreaper():
    # An orphaned setsid()/double-fork descendant reparents here, not to PID 1.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno))
    CHILDREN.read_text()


def child_snapshot(pid):
    """Record the process being killed while it is still our unreaped child."""
    record = {'pid': pid, 'signal': 'SIGKILL',
              'observed_at': datetime.now(timezone.utc).isoformat()}
    root = Path('/proc') / str(pid)
    try:
        fields = (root / 'stat').read_text().rsplit(')', 1)[1].split()
        record.update(state=fields[0], ppid=int(fields[1]), start_time=fields[19])
        record['cmdline'] = (root / 'cmdline').read_bytes().decode(
            errors='replace').rstrip('\0').split('\0')
        record['cwd'] = os.readlink(root / 'cwd')
    except (OSError, IndexError, ValueError):
        pass
    return record


def main():
    parent, report, *argv = sys.argv[1:]
    parent = int(parent)
    report = Path(report)
    cleanup_report = report.with_name(report.stem.removesuffix('.guard') + '.cleanup.json')
    signal_seen = None
    killed = {}

    def request_stop(signum, _frame):
        nonlocal signal_seen
        signal_seen = signum

    def fail(reason):
        print(f'[process-guard] {reason}', file=sys.stderr, flush=True)
        try:
            report.write_text(json.dumps({'error': reason, 'processes': list(killed.values())})
                              + '\n', encoding='utf-8')
        except OSError:
            pass
        return 125

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, request_stop)
    try:
        become_subreaper()
        if os.getppid() != parent or signal_seen is not None:
            return fail('batch stopped before command launch')
        # The guard holds the inherited batch lock, but the actual command does not.
        child = subprocess.Popen(argv, close_fds=True)
    except OSError as error:
        return fail(f'cannot start local command: {error}')

    reason = None
    cleanup_reason = None
    exit_deadline = None
    while True:
        # The guard is single-threaded, and this is its only waitpid call site.
        # A direct child PID cannot be reused until the guard reaps it.
        while True:
            try:
                pid, status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                if reason is not None:
                    return fail(f'{reason}; local subprocess tree cleaned up')
                code = child.returncode
                if code is None:
                    return fail('lost status of the supervised command')
                if cleanup_reason is not None:
                    result = {'status': 'cleaned_up', 'reason': cleanup_reason,
                              'command_exit_code': code, 'wait_seconds': EXIT_GRACE,
                              'processes': list(killed.values())}
                    try:
                        cleanup_report.write_text(json.dumps(result) + '\n', encoding='utf-8')
                    except OSError:
                        pass
                    print(f'[process-guard] local subprocess tree cleaned up; '
                          f'preserving command exit code {code}', file=sys.stderr, flush=True)
                if code < 0:
                    sig = -code
                    if sig != signal.SIGKILL:
                        signal.signal(sig, signal.SIG_DFL)
                    os.kill(os.getpid(), sig)
                    return 128 + sig
                return code
            if not pid:
                break
            if pid == child.pid:
                child.returncode = os.waitstatus_to_exitcode(status)

        if reason is None:
            if signal_seen is not None:
                reason = f'batch interrupted by {signal.Signals(signal_seen).name}'
            elif os.getppid() != parent:
                reason = 'batch process disappeared'
            elif child.returncode is not None and cleanup_reason is None:
                # Wait once after the command exits, then kill residual descendants.
                # Interrupts and parent death bypass this exit-only grace.
                if exit_deadline is None:
                    exit_deadline = time.monotonic() + EXIT_GRACE
                    print(f'[process-guard] command exited; waiting up to {EXIT_GRACE} seconds '
                          'for local subprocesses to exit', file=sys.stderr, flush=True)
                if time.monotonic() >= exit_deadline:
                    cleanup_reason = 'command exited with live subprocesses'
                    print(f'[process-guard] {cleanup_reason}; killing residual '
                          'subprocesses with SIGKILL', file=sys.stderr, flush=True)
            if reason is not None:
                print(f'[process-guard] {reason}; killing local subprocess tree '
                      'with SIGKILL', file=sys.stderr, flush=True)
        if reason is not None or cleanup_reason is not None:
            # Signal only our children. Once each exits, their surviving children
            # are adopted by us and enter the same cleanup loop, even across sessions.
            for pid in map(int, CHILDREN.read_text().split()):
                if pid not in killed:
                    killed[pid] = child_snapshot(pid)
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    continue
        time.sleep(POLL)


if __name__ == '__main__':
    raise SystemExit(main())
