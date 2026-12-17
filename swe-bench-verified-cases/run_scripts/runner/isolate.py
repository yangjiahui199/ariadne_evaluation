"""Use Linux namespaces with writable mounts limited to explicitly owned paths."""

from pathlib import Path
import shutil

from run_scripts.common import ROOT, RUNTIME, BenchmarkError, inside


def command(argv, cwd, writable):
    program = shutil.which('bwrap')
    if not program:
        raise BenchmarkError('Local execution requires bubblewrap; isolation never falls back to shared writes')
    cwd = inside(cwd)
    writable = [inside(path) for path in writable]
    allowed = sorted(set(writable), key=lambda path: (len(path.parts), str(path)))
    args = [program, '--ro-bind', '/', '/', '--unshare-pid', '--proc', '/proc', '--dev', '/dev',
            '--die-with-parent', '--cap-drop', 'ALL', '--tmpfs', str(ROOT.parent)]
    for path in [Path('/root/.trae'), Path('/root/.ariadne')]:
        if path.exists():
            args.extend(['--tmpfs', str(path)])
    for path in [RUNTIME / 'tools', RUNTIME / 'pythons']:
        if path.is_dir():
            args.extend(['--ro-bind', str(path), str(path)])
    for path in allowed:
        path.mkdir(parents=True, exist_ok=True)
        args.extend(['--bind', str(path), str(path)])
    temporary = writable[-1] / 'sandbox-tmp'
    temporary.mkdir(exist_ok=True)
    args.extend(['--bind', str(temporary), '/tmp', '--chdir', str(cwd), '--', *map(str, argv)])
    return args
