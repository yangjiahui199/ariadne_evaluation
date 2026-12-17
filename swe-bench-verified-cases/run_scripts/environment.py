"""Prepare real local source trees and independent Python environments."""

import json
import hashlib
import http.client
import io
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tarfile
import urllib.request

from run_scripts.common import ROOT, RUNTIME, BenchmarkError, RunInterrupted, base_env, check_cancel, inside, lock, read_json, run_logged, write_json
from run_scripts.profiles import patch_files
from run_scripts.runner.isolate import command as isolated

INDEX = 'https://pypi.org/simple'
UV = RUNTIME / 'tools/python-tools/bin/uv'


def local_base(workspace, row):
    metadata = Path(workspace) / '.git/swebench-source.json'
    return read_json(metadata)['local_base_commit'] if metadata.is_file() else row['base_commit']


def source_archive(row, workspace, evidence, *, lock_fds=(), cancel_check=None):
    """Use the official immutable commit archive when Git transport is unavailable."""
    check_cancel(cancel_check)
    archives = RUNTIME / 'source-archives'
    archives.mkdir(parents=True, exist_ok=True)
    archive = archives / (row['instance_id'] + '.tar.gz')
    archive_manifest = archive.with_suffix('.json')
    url = f'https://codeload.github.com/{row["repo"]}/tar.gz/{row["base_commit"]}'
    with lock(archive.with_suffix('.lock'), blocking=True, cancel_check=cancel_check):
        if not archive.is_file():
            error = None
            for attempt in range(3):
                check_cancel(cancel_check)
                temporary = archive.with_name(archive.name + f'.tmp-{os.getpid()}')
                try:
                    print(f'[source] archive {row["instance_id"]}, attempt {attempt + 1}', flush=True)
                    with urllib.request.urlopen(url, timeout=5) as response, temporary.open('wb') as output:
                        while True:
                            check_cancel(cancel_check)
                            chunk = response.read1(256 * 1024)
                            if not chunk:
                                break
                            output.write(chunk)
                    with tarfile.open(temporary):
                        pass
                    temporary.replace(archive)
                    error = None
                    break
                except RunInterrupted:
                    temporary.unlink(missing_ok=True)
                    raise
                except (OSError, http.client.HTTPException, tarfile.TarError) as failure:
                    error = failure
                    temporary.unlink(missing_ok=True)
            if error is not None:
                raise BenchmarkError(f'Official archive download failed after retries: {error}') from error
        check_cancel(cancel_check)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if archive_manifest.is_file() and read_json(archive_manifest)['archive_sha256'] != digest:
            raise BenchmarkError('Cached official source archive was changed')
        write_json(archive_manifest, {'source_commit': row['base_commit'], 'url': url, 'archive_sha256': digest})
    check_cancel(cancel_check)
    workspace.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as source:
        for member in source:
            check_cancel(cancel_check)
            parts = Path(member.name).parts[1:]
            if not parts:
                continue
            relative = Path(*parts)
            if relative.is_absolute() or '..' in relative.parts or relative.parts[0] == '.git':
                raise BenchmarkError('Unsafe official source archive path')
            target = workspace / relative
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.extractfile(member) as content, target.open('wb') as output:
                    while True:
                        check_cancel(cancel_check)
                        chunk = content.read(256 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                target.chmod(member.mode & 0o777)
            elif member.issym():
                if Path(member.linkname).is_absolute() or not (target.parent / member.linkname).resolve().is_relative_to(workspace):
                    raise BenchmarkError('Unsafe official source archive symlink')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(member.linkname)
    env = base_env(evidence / 'tmp')
    env.update(GIT_AUTHOR_NAME='SWE-bench local source', GIT_AUTHOR_EMAIL='benchmark@example.invalid',
               GIT_COMMITTER_NAME='SWE-bench local source', GIT_COMMITTER_EMAIL='benchmark@example.invalid',
               GIT_AUTHOR_DATE=row['created_at'], GIT_COMMITTER_DATE=row['created_at'])
    run_logged(['git', 'init'], workspace, evidence / 'archive-init', env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    run_logged(['git', 'add', '-f', '-A', '--', '.'], workspace, evidence / 'archive-index', env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    run_logged(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '--no-gpg-sign', '-m',
                f'Official source archive {row["repo"]}@{row["base_commit"]}'], workspace, evidence / 'archive-baseline', env=env,
               lock_fds=lock_fds, cancel_check=cancel_check)
    check_cancel(cancel_check)
    baseline = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=workspace, text=True).strip()
    metadata = {'transport': 'official_commit_archive', 'source_commit': row['base_commit'],
                'local_base_commit': baseline, 'url': url, 'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}
    write_json(evidence / 'source.json', metadata)
    (workspace / '.git/swebench-source.json').write_text(json.dumps(metadata, indent=2) + '\n')
    (workspace / '.git/info/exclude').write_text('.ariadne/\n.swe-bench/\nartifacts/swe-bench/\n')
    return metadata


def python_path(version):
    if version == '3.11':
        path = shutil.which('python3.11')
        if path:
            return Path(path)
    candidates = [RUNTIME / f'pythons/cpython-{version}/bin/python',
                  *sorted((RUNTIME / 'pythons').glob(f'cpython-{version}*/bin/python*'))]
    for path in candidates:
        if path.is_file() and not path.name.endswith('-config'):
            return path
    raise BenchmarkError(f'Local Python {version} is not installed. Run run_scripts/setup/bootstrap.py first.')


def environment_variables(prefix, temporary):
    env = base_env(temporary)
    env.update(VIRTUAL_ENV=str(prefix), PATH=str(prefix / 'bin') + os.pathsep + env.get('PATH', ''),
               XDG_CACHE_HOME=str(temporary / 'cache'), XDG_CONFIG_HOME=str(temporary / 'config'),
               MPLCONFIGDIR=str(temporary / 'matplotlib'), PYTHONWARNINGS='ignore::DeprecationWarning',
               UV_CACHE_DIR=str(temporary / 'uv-cache'), PIP_CACHE_DIR=str(temporary / 'pip-cache'))
    for key in ['PYTEST_ADDOPTS', 'DJANGO_SETTINGS_MODULE', 'TOX_ENV_NAME']:
        env.pop(key, None)
    return env


def clear_stale_cache_locks(cache, evidence):
    """Only run under the benchmark's exclusive cache flock."""
    active = []
    for process in Path('/proc').iterdir():
        if not process.name.isdigit():
            continue
        try:
            args = (process / 'cmdline').read_bytes().split(b'\0')
            if not args or not Path(args[0].decode(errors='replace')).name.startswith('git'):
                continue
            git_dirs = [item[8:] for item in (process / 'environ').read_bytes().split(b'\0') if item.startswith(b'GIT_DIR=')]
            if str(cache).encode() in b'\0'.join(args) or str(cache).encode() in git_dirs:
                active.append(int(process.name))
        except (OSError, ValueError):
            pass
    if active:
        raise BenchmarkError(f'Source cache still has live Git processes: {active}')
    removed = []
    for path in cache.rglob('*.lock') if cache.exists() else []:
        path.unlink()
        removed.append(str(path.relative_to(cache)))
    if removed:
        write_json(evidence / 'recovered-cache-locks.json', {'cache': str(cache), 'removed': removed, 'active_git_processes': []})


def prepare_source(row, workspace, evidence, *, lock_fds=(), cancel_check=None):
    check_cancel(cancel_check)
    workspace, evidence = inside(workspace), inside(evidence)
    cache = RUNTIME / 'repositories' / row['repo'].replace('/', '__')
    cache.parent.mkdir(parents=True, exist_ok=True)
    temporary = evidence / 'tmp'
    if (RUNTIME / 'source-archives' / (row['instance_id'] + '.tar.gz')).is_file():
        source_archive(row, workspace, evidence, lock_fds=lock_fds, cancel_check=cancel_check)
        return
    env = base_env(temporary)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
    ref = 'refs/cases/' + row['instance_id']
    with lock(cache.with_suffix('.lock'), blocking=True, cancel_check=cancel_check) as cache_fd:
        cache_fds = (*lock_fds, cache_fd)
        clear_stale_cache_locks(cache, evidence)
        if not cache.exists():
            run_logged(['git', 'init', '--bare', str(cache)], cache.parent, evidence / 'cache-init', env=env,
                       lock_fds=cache_fds, cancel_check=cancel_check)
        exists = subprocess.run(['git', '--git-dir', str(cache), 'cat-file', '-e', row['base_commit']],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if not exists:
            endpoints = [(os.environ.get('SWE_BENCH_GITHUB_IPV4', '140.82.112.4'), f'https://github.com/{row["repo"]}.git'),
                         ('20.205.243.166', f'https://github.com/{row["repo"]}.git'),
                         (None, f'https://gitclone.com/github.com/{row["repo"]}.git'),
                         (None, f'https://github.com/{row["repo"]}.git')]
            for attempt, (address, remote) in enumerate(endpoints):
                check_cancel(cancel_check)
                transport = ['-c', f'http.curloptResolve=github.com:443:{address}'] if address else []
                record = run_logged(['git', '-c', 'http.version=HTTP/1.1', *transport, '--git-dir', str(cache), 'fetch', '--depth', '1', '--no-tags',
                                     remote, f'{row["base_commit"]}:{ref}'],
                                    cache.parent, evidence / f'source-fetch-{attempt + 1}', env=env,
                                    timeout=90, check=False, lock_fds=cache_fds, cancel_check=cancel_check)
                if record['exit_code'] == 0:
                    break
                if attempt == 0:
                    try:
                        source_archive(row, workspace, evidence, lock_fds=cache_fds, cancel_check=cancel_check)
                        return
                    except RunInterrupted:
                        raise
                    except (OSError, ValueError, BenchmarkError) as error:
                        write_json(evidence / 'archive-download-error.json', {'error': str(error)})
                        if workspace.exists():
                            shutil.rmtree(workspace)
            else:
                try:
                    source_archive(row, workspace, evidence, lock_fds=cache_fds, cancel_check=cancel_check)
                    return
                except RunInterrupted:
                    raise
                except (OSError, ValueError, BenchmarkError) as error:
                    write_json(evidence / 'archive-download-error.json', {'url': f'https://codeload.github.com/{row["repo"]}/tar.gz/{row["base_commit"]}', 'error': str(error)})
                # Some mirrors only advertise branch/PR refs. Fetching the PR
                # ancestry into the private cache can recover the exact base.
                # Workspaces still receive only the declared base commit.
                number = row['instance_id'].rsplit('-', 1)[-1]
                pull_ref = f'refs/cache-pulls/{number}'
                recovered = False
                for attempt, (address, remote) in enumerate(endpoints):
                    check_cancel(cancel_check)
                    transport = ['-c', f'http.curloptResolve=github.com:443:{address}'] if address else []
                    record = run_logged(['git', '-c', 'http.version=HTTP/1.1', *transport, '--git-dir', str(cache),
                                         'fetch', '--depth', '128', '--no-tags', remote,
                                         f'refs/pull/{number}/head:{pull_ref}'], cache.parent,
                                        evidence / f'pr-ancestry-fetch-{attempt + 1}', env=env,
                                        timeout=90, check=False, lock_fds=cache_fds, cancel_check=cancel_check)
                    present = subprocess.run(['git', '--git-dir', str(cache), 'cat-file', '-e', row['base_commit']],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
                    if record['exit_code'] == 0 and present:
                        run_logged(['git', '--git-dir', str(cache), 'update-ref', ref, row['base_commit']],
                                   cache.parent, evidence / 'recovered-base-ref', env=env,
                                   lock_fds=cache_fds, cancel_check=cancel_check)
                        recovered = True
                        break
                if not recovered:
                    raise BenchmarkError(f'Source download failed after direct, mirror and ancestry attempts; see {evidence}')
        else:
            run_logged(['git', '--git-dir', str(cache), 'update-ref', ref, row['base_commit']],
                       cache.parent, evidence / 'source-ref', env=env, lock_fds=cache_fds, cancel_check=cancel_check)
        check_cancel(cancel_check)
        workspace.mkdir(parents=True, exist_ok=True)
        run_logged(['git', 'init', str(workspace)], workspace, evidence / 'workspace-init', env=env,
                   lock_fds=cache_fds, cancel_check=cancel_check)
        run_logged(['git', 'fetch', '--depth', '1', '--update-shallow', '--no-tags', str(cache), ref],
                   workspace, evidence / 'workspace-fetch', env=env, lock_fds=cache_fds, cancel_check=cancel_check)
    run_logged(['git', 'checkout', '--detach', row['base_commit']], workspace, evidence / 'workspace-checkout',
               env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    check_cancel(cancel_check)
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=workspace, text=True).strip()
    if actual != row['base_commit']:
        raise BenchmarkError('Source checkout does not match the declared base commit')
    (workspace / '.git/info/exclude').write_text('.ariadne/\n.swe-bench/\nartifacts/swe-bench/\n', encoding='utf-8')
    write_json(evidence / 'source.json', {'transport': 'git', 'source_commit': row['base_commit'], 'local_base_commit': actual})


def install_project(workspace, prefix, evidence, environment, *, sandbox=False, lock_fds=(), cancel_check=None):
    check_cancel(cancel_check)
    temporary = prefix.parent / 'tmp'
    env = environment_variables(prefix, temporary)
    if environment.get('project_version_override'):
        env['SETUPTOOLS_SCM_PRETEND_VERSION'] = environment['project_version_override']
    argv = [str(UV), 'pip', 'install', '--python', str(prefix / 'bin/python'), '--index-url', INDEX,
            '--no-deps', '--no-build-isolation', '--no-cache', '--reinstall', '-e', str(workspace)]
    if environment.get('editable_mode'):
        argv += ['--config-settings', 'editable_mode=' + environment['editable_mode']]
    if sandbox:
        argv = isolated(argv, workspace, [workspace, prefix, temporary])
        env.update(TMPDIR='/tmp', TMP='/tmp', TEMP='/tmp')
    return run_logged(argv, workspace, evidence / 'install-project',
                      env=env, timeout=environment['install_timeout_seconds'],
                      lock_fds=lock_fds, cancel_check=cancel_check)


def prepare(row, environment, workspace, prefix, evidence, *, requirements=None, lock_fds=(), cancel_check=None):
    check_cancel(cancel_check)
    if not UV.is_file():
        raise BenchmarkError('The local uv binary is missing; run setup/bootstrap.py')
    prepare_source(row, workspace, evidence, lock_fds=lock_fds, cancel_check=cancel_check)
    check_cancel(cancel_check)
    prefix, evidence = inside(prefix), inside(evidence)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    temporary = prefix.parent / 'tmp'
    env = base_env(temporary)
    run_logged([str(UV), 'venv', '--python', str(python_path(environment['python'])), str(prefix)],
               workspace, evidence / 'venv', env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    deps = requirements or environment['requirements']
    run_logged([str(UV), 'pip', 'install', '--python', str(prefix / 'bin/python'), '--index-url', INDEX, *deps],
               workspace, evidence / 'dependencies', env=env, timeout=environment['install_timeout_seconds'],
               lock_fds=lock_fds, cancel_check=cancel_check)
    install_project(workspace, prefix, evidence, environment, lock_fds=lock_fds, cancel_check=cancel_check)
    run_logged(['git', 'reset', '--hard', local_base(workspace, row)], workspace, evidence / 'pristine-source',
               env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    record = run_logged([str(UV), 'pip', 'freeze', '--python', str(prefix / 'bin/python')], workspace,
                        evidence / 'freeze-requirements', env=env, lock_fds=lock_fds, cancel_check=cancel_check)
    check_cancel(cancel_check)
    freeze = (ROOT / record['stdout']).read_text()
    (evidence / 'requirements.freeze.txt').write_text(freeze, encoding='utf-8')
    return environment_variables(prefix, temporary)


def apply_patch(workspace, patch, evidence, name, *, env=None, lock_fds=(), cancel_check=None):
    return run_logged(['git', 'apply', '--whitespace=nowarn', '-'], workspace, evidence / name,
                      env=env, text=patch, lock_fds=lock_fds, cancel_check=cancel_check)


def reset_test_files(row, workspace, evidence, env, *, lock_fds=(), cancel_check=None):
    baseline = local_base(workspace, row)
    for number, name in enumerate(patch_files(row['test_patch'])):
        check_cancel(cancel_check)
        exists = subprocess.run(['git', 'cat-file', '-e', f'{baseline}:{name}'], cwd=workspace,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if exists:
            run_logged(['git', 'checkout', baseline, '--', name], workspace,
                       evidence / f'reset-test-{number}', env=env, lock_fds=lock_fds, cancel_check=cancel_check)
        else:
            path = inside(workspace / name)
            if path.is_file() or path.is_symlink():
                path.unlink()


def run_tests(row, environment, workspace, prefix, evidence, *, lock_fds=(), cancel_check=None):
    check_cancel(cancel_check)
    from run_scripts.official import constants
    temporary = prefix.parent / 'tmp'
    env = environment_variables(prefix, temporary)
    env.update(TMPDIR='/tmp', TMP='/tmp', TEMP='/tmp')
    argv = [str(prefix / 'bin/python') if arg == 'python' else arg for arg in environment['test_command']]
    record = run_logged(isolated(argv, workspace, [workspace, prefix, temporary]), workspace,
                        evidence / 'tests', env=env, check=False,
                        timeout=environment['test_timeout_seconds'], lock_fds=lock_fds, cancel_check=cancel_check)
    check_cancel(cancel_check)
    stdout = (ROOT / record['stdout']).read_text(encoding='utf-8', errors='replace')
    stderr = (ROOT / record['stderr']).read_text(encoding='utf-8', errors='replace')
    timeout_marker = constants.TESTS_TIMEOUT + '\n' if record['timed_out'] else ''
    log = evidence / 'test-output.log'
    log.write_text(f'{timeout_marker}{constants.START_TEST_OUTPUT}\n{stdout}\n{stderr}\n'
                   f'{constants.END_TEST_OUTPUT}\n{constants.TEST_EXIT_CODE} {record["exit_code"]}\n', encoding='utf-8')
    normalization = environment.get('log_normalization')
    if normalization in {'django_unittest_identifier_aliases', 'pytest_verbose_status_aliases'}:
        from run_scripts.log_normalization import django_aliases, pytest_status_aliases
        processor = django_aliases if normalization == 'django_unittest_identifier_aliases' else pytest_status_aliases
        raw = log.with_name('test-output.raw.log')
        log.rename(raw)
        normalized, aliases = processor(raw.read_text(encoding='utf-8'))
        log.write_text(normalized, encoding='utf-8')
        write_json(log.with_name('normalization.json'), {'method': normalization,
                   'raw_log': str(raw.relative_to(ROOT)), 'aliases': aliases})
    return log, record


def public_helper(workspace, prefix, environment):
    directory = workspace / '.swe-bench'
    directory.mkdir(exist_ok=True)
    argv = [str(prefix / 'bin/python') if arg == 'python' else arg for arg in environment['test_command']]
    helper = directory / 'run-tests'
    helper.write_text('#!/bin/sh\nexec ' + shlex.join(argv) + ' "$@"\n', encoding='utf-8')
    helper.chmod(0o755)
