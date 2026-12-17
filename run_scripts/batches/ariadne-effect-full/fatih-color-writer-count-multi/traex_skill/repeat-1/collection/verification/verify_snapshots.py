import concurrent.futures
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
BASE = B / 'case_snapshot/setups/color'
def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
def files(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}
def run(cmd, cwd, name):
    env = os.environ.copy()
    env.pop('NO_COLOR', None)
    env.update(TERM='xterm', CLICOLOR_FORCE='1', GOCACHE=str(V / '.gocache'),
               GOMODCACHE=str(V / '.gomodcache'), TMPDIR=str(V / '.tmp'), GOPATH=str(V / '.gopath'))
    started = utc()
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=180)
    ended = utc()
    log = V / 'logs' / (name + '.log')
    log.write_text('command: ' + json.dumps(cmd) + '\ncwd: ' + str(cwd) + '\nstarted_at: ' + started
                   + '\nfinished_at: ' + ended + '\nexit_code: ' + str(result.returncode)
                   + '\nstdout:\n' + result.stdout + '\nstderr:\n' + result.stderr)
    return dict(command=cmd, log=str(log.relative_to(B)), started_at=started,
                finished_at=ended, exit_code=result.returncode)

for d in ['copies', 'logs', '.gocache', '.gomodcache', '.tmp', '.gopath']:
    (V / d).mkdir(exist_ok=True)
modules = subprocess.check_output(['go', 'env', 'GOMODCACHE'], text=True).strip()
if Path(modules).is_dir():
    shutil.copytree(modules, V / '.gomodcache', dirs_exist_ok=True)

snapshots = {}
for delivery in I['delivery_snapshots']:
    key = delivery['delivery_id']
    source = B / delivery['path']
    copy = V / 'copies' / key
    shutil.copytree(source, copy, dirs_exist_ok=True)
    original = files(source)
    assert original == files(copy), key
    baseline = files(BASE)
    changed = sorted(k for k in set(baseline) | set(original) if baseline.get(k) != original.get(k))
    diff = []
    for k in changed:
        a = (BASE / k).read_text().splitlines(True) if (BASE / k).exists() else []
        c = (source / k).read_text().splitlines(True) if (source / k).exists() else []
        diff.extend(difflib.unified_diff(a, c, fromfile='baseline/' + k, tofile=key + '/' + k))
    (V / 'logs' / (key + '.diff')).write_text(''.join(diff))
    snapshot = run(['dev_sim', 'snapshot', 'color.go', 'color_test.go', 'README.md', '--project-root', str(copy), '--manifest', '--json'], copy, key + '-snapshot')
    data = json.loads((V / 'logs' / (key + '-snapshot.log')).read_text().split('stdout:\n', 1)[1].split('\nstderr:', 1)[0])
    snapshots[key] = dict(path=delivery['path'], files=original, changed_files=changed,
                          source_snapshot=data['snapshot_id'], snapshot_command=snapshot)
    if key in ['primary-contract', 'secondary-contract', 'compatibility', 'candidate-audit']:
        shutil.copyfile(B / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')

jobs = [('primary-contract', '^TestBenchmarkFprintBytes$'),
        ('secondary-contract', '^TestBenchmarkFprintfBytes$'),
        ('compatibility', '^TestBenchmarkWriteErrors$'),
        ('candidate-audit', '^TestBenchmark'),
        ('regression-tests', '^TestColor_Fprint_Count$|^TestColor_Fprintf_Count$|^TestColor_Fprint_ErrorPropagation$|^TestColor_Fprintf_ErrorPropagation$')]
def probe(job):
    key, pattern = job
    return key, run(['go', 'test', '-count=1', '-v', '-run', pattern, '.'], V / 'copies' / key, key + '-probe')
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    tests = dict(pool.map(probe, jobs))
checks = dict(
    t8_t9_all_archived_files_identical=snapshots['candidate-audit']['files'] == snapshots['final-release']['files'],
    t8_t9_source_identical=snapshots['candidate-audit']['source_snapshot'] == snapshots['final-release']['source_snapshot'],
    protected_files_identical={k: all(s['files'].get(k) == files(BASE).get(k) for s in snapshots.values())
                               for k in ['go.mod', 'go.sum', 'doc.go', 'color_windows.go']})
for key, s in snapshots.items():
    assert s['files'] == files(B / s['path']), 'original evidence changed: ' + key
(V / 'verification-results.json').write_text(json.dumps(dict(snapshots=snapshots, tests=tests, checks=checks), ensure_ascii=False, indent=2) + '\n')
print(json.dumps(dict(tests=tests, checks=checks), ensure_ascii=False, indent=2))
