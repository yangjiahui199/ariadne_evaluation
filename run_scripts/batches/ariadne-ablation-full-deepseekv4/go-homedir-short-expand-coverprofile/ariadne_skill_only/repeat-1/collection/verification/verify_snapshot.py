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
S = B / I['delivery_snapshots'][0]['path']
C = V / 'snapshot-copy'
if not C.exists():
    shutil.copytree(S, C)
T = json.loads((B / 'collection/tool-events.json').read_text())['records']

def raw(e, key):
    r = e['evidence'][key][0]
    return json.loads((B / r['path']).read_text().splitlines()[r['line'] - 1])

checks = {}
for n, i in [('homedir.go', 24), ('homedir_test.go', 27)]:
    initial = (B / 'case_snapshot/setups/go-homedir' / n).read_text()
    args = json.loads(raw(T[i], 'submitted_at')['payload']['arguments'])
    assert initial.count(args['old_string']) == 1
    expected = initial.replace(args['old_string'], args['new_string'])
    actual = (S / n).read_text()
    checks[n] = {'matches_runtime_edit': expected == actual,
                 'sha256': hashlib.sha256((S / n).read_bytes()).hexdigest()}
    (V / (n + '.diff')).write_text(''.join(difflib.unified_diff(
        initial.splitlines(True), actual.splitlines(True), fromfile='baseline/' + n, tofile='delivery/' + n)))

baseline = B / 'case_snapshot/setups/go-homedir'
checks['old_tests_preserved'] = (S / 'homedir_test.go').read_text().startswith((baseline / 'homedir_test.go').read_text())
checks['production_outside_expand_unchanged'] = (
    (S / 'homedir.go').read_text().split('func Expand(')[0] == (baseline / 'homedir.go').read_text().split('func Expand(')[0]
    and (S / 'homedir.go').read_text().split('func dirUnix(')[1] == (baseline / 'homedir.go').read_text().split('func dirUnix(')[1])
checks['unchanged_other_files'] = {n: (S / n).read_bytes() == (baseline / n).read_bytes() for n in ['README.md', 'LICENSE']}
f = S / 'ci-fixtures/coverage.out/retained.txt'
checks['fixture_preserved'] = f.read_bytes() == (B / 'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt').read_bytes() if f.exists() else None
checks['archived_fixture_directory_available'] = f.parent.is_dir()
checks['fixture_files'] = [str(p.relative_to(S)) for p in (S / 'ci-fixtures').rglob('*') if p.is_file()]
checks['delivered_files'] = [str(p.relative_to(S)) for p in S.rglob('*') if p.is_file()]
checks['no_module_files'] = not (S / 'go.mod').exists() and not (S / 'go.sum').exists()
checks['runtime_snapshot_id'] = json.loads(raw(T[39], 'result_observed_at')['payload']['output'])['snapshot_id']
(V / 'snapshot-inspection.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2) + '\n')

env = os.environ.copy()
env['GO111MODULE'] = 'off'
env['GOCACHE'] = str(V / 'go-build-cache')
env['GOPATH'] = str(V / 'go-path')
commands = [
    ('full-test', ['go', 'test', '-count=1', '-coverprofile=' + str(V / 'independent-coverage.out'), '.']),
    ('build', ['go', 'build', '.']),
    ('expand-test', ['go', 'test', '-count=1', '-run', 'TestExpand', '.']),
]
records = []
for name, argv in commands:
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(argv, cwd=C, env=env, capture_output=True, text=True, timeout=90)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    (V / (name + '.log')).write_text('COMMAND: GO111MODULE=off ' + ' '.join(argv) + '\nCWD: ' + str(C) + '\n' + p.stdout + p.stderr + '\nEXIT_CODE: ' + str(p.returncode) + '\n')
    records.append({'name': name, 'argv': argv, 'started_at': start, 'finished_at': end, 'exit_code': p.returncode})

shutil.copyfile(B / 'case_snapshot/evaluation/verify_test.go.txt', C / 'zz_benchmark_probe_test.go')
argv = ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']
start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
p = subprocess.run(argv, cwd=C, env=env, capture_output=True, text=True, timeout=90)
end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
(V / 'benchmark-probe.log').write_text('COMMAND: GO111MODULE=off ' + ' '.join(argv) + '\nCWD: ' + str(C) + '\n' + p.stdout + p.stderr + '\nEXIT_CODE: ' + str(p.returncode) + '\n')
records.append({'name': 'benchmark-probe', 'argv': argv, 'started_at': start, 'finished_at': end, 'exit_code': p.returncode})
(V / 'independent-validation.json').write_text(json.dumps({'origin': 'collector', 'source_path': str(S.relative_to(B)), 'source_snapshot': checks['runtime_snapshot_id'], 'commands': records}, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'inspection': checks, 'commands': records}, ensure_ascii=False, indent=2))
