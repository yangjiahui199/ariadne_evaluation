"""Freeze actual source changes without staging ignored runtime directories."""

from pathlib import Path
import hashlib
import os
import subprocess

from run_scripts.common import ROOT, BenchmarkError, check_cancel, event, read_json, run_logged, sha256, utc, write_json
from run_scripts.runner.adapters import archive

EXCLUDED = ('.ariadne/', '.swe-bench/', 'artifacts/swe-bench/')


def source_fingerprint(workspace, *, cancel_check=None):
    check_cancel(cancel_check)
    names = subprocess.check_output(['git', 'ls-files', '-co', '--exclude-standard', '-z'], cwd=workspace).split(b'\0')
    digest = hashlib.sha256()
    for name in sorted(set(names)):
        check_cancel(cancel_check)
        if not name or name.decode().startswith(EXCLUDED):
            continue
        path = workspace / name.decode()
        if path.is_symlink():
            content = os.readlink(path).encode()
        elif path.is_file():
            content = path.read_bytes()
        else:
            continue
        digest.update(name + b'\0' + content + b'\0')
    return digest.hexdigest()


def freeze(repeat, result, *, env=None, lock_fds=(), cancel_check=None):
    check_cancel(cancel_check)
    workspace, evidence = repeat / 'workspace', repeat / 'evidences'
    names = subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '-z'], cwd=workspace).split(b'\0')
    names = [name.decode() for name in names if name and not name.decode().startswith(EXCLUDED)]
    if names:
        run_logged(['git', 'add', '-N', '--', *names], workspace, evidence / 'freeze-new-files',
                   env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    pathspec = ['.', *[f':(exclude){name.rstrip("/")}' for name in EXCLUDED],
                *[f':(exclude){name}**' for name in EXCLUDED]]
    patch_path = evidence / 'candidate.patch'
    record = run_logged(['git', 'diff', '--binary', result['base_commit'], '--', *pathspec], workspace,
                        evidence / 'freeze-diff', env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    check_cancel(cancel_check)
    patch_path.write_bytes((ROOT / record['stdout']).read_bytes())
    candidate = {'path': str(patch_path.relative_to(ROOT)), 'sha256': sha256(patch_path),
                 'frozen_at': utc(), 'base_commit': result['base_commit']}
    event(evidence / 'deliveries.jsonl', 'candidate.frozen', run_id=result['run_id'], **candidate)
    return candidate


def recover(repeat, *, lock_fds=(), cancel_check=None):
    check_cancel(cancel_check)
    result = read_json(repeat / 'result.json')
    turn = result.get('turn', {})
    if result.get('phase') != 'freeze' or turn.get('status') not in {'success', 'failed', 'canceled'}:
        raise BenchmarkError('Only a verified terminal model run interrupted during freezing can be recovered')
    command = read_json(repeat / 'evidences/commands/turn-01.command.json')
    if command.get('exit_code') != turn.get('exit_code') or not command.get('ended_at'):
        raise BenchmarkError('The terminal turn has no matching completed command evidence')
    recorded = result.get('source_fingerprint')
    if recorded and recorded != source_fingerprint(repeat / 'workspace', cancel_check=cancel_check):
        raise BenchmarkError('Source changed after the recorded terminal model delivery')
    result.setdefault('recovery', []).append({'at': utc(), 'phase': 'freeze', 'previous_error': result.get('error')})
    result['candidate'] = freeze(repeat, result, lock_fds=lock_fds, cancel_check=cancel_check)
    archive(repeat / '.runtime', repeat / 'evidences', cancel_check=cancel_check)
    check_cancel(cancel_check)
    result.update(status='finished' if turn['status'] == 'success' and turn['exit_code'] == 0 else 'finished_with_errors',
                  phase='finished', ended_at=utc())
    result.pop('error', None)
    write_json(repeat / 'result.json', result)
    write_json(repeat / 'finished.json', {'run_id': result['run_id'], 'status': result['status'], 'ended_at': result['ended_at']})
    return result
