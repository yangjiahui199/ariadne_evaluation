import datetime
import difflib
import hashlib
import json
import os
import pathlib
import shutil
import subprocess

v = pathlib.Path(__file__).resolve().parent
b = v.parent.parent
entry = json.loads((b / 'collection/collect-input.json').read_text())
snap = b / entry['delivery_snapshots'][0]['path']
copy = v / 'candidate-copy'
shutil.copytree(snap, copy, dirs_exist_ok=True)
# The delivery archive excludes the fixture. Copy the retained run fixture as
# auxiliary verification data, and explicitly record this provenance.
fixture = b / 'workspace/ci-fixtures'
shutil.copytree(fixture, copy / 'ci-fixtures', dirs_exist_ok=True)
case = b / 'case_snapshot'
baseline = case / 'setups/go-homedir'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
scope = {'snapshot_path': str(snap.relative_to(b)), 'files': {},
         'fixture_source': 'workspace/ci-fixtures',
         'fixture_archived_in_delivery': False, 'diffs': {}}
for p in sorted(snap.iterdir()):
    if p.is_file():
        q = baseline / p.name
        scope['files'][p.name] = {'candidate_sha256': sha(p),
                                'baseline_sha256': sha(q)}
        if p.read_bytes() != q.read_bytes():
            scope['diffs'][p.name] = ''.join(difflib.unified_diff(
                q.read_text().splitlines(True), p.read_text().splitlines(True),
                fromfile='baseline/' + p.name, tofile='candidate/' + p.name))
scope['changed_files'] = list(scope['diffs'])
scope['fixture_matches_setup'] = all(
    (case / 'setups' / p.relative_to(b / 'workspace')).read_bytes() == p.read_bytes()
    for p in fixture.rglob('*') if p.is_file())
scope['fixture_sha256'] = sha(fixture / 'coverage.out/retained.txt')
scope['original_baseline_source_sha256'] = sha(baseline / 'homedir.go')
scope['source_matches_runtime_manifest'] = False
idx = json.loads((v / 'tool-index.json').read_text())
for x in idx:
    if x['name'] == 'Bash' and 'review manifest' in str(x['arguments']):
        for line in str(x['output']).splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get('manifest'):
                h = {a['path']: a.get('sha256') for a in d['manifest']}
                if h.get('homedir.go') == sha(snap / 'homedir.go') and h.get('homedir_test.go') == sha(snap / 'homedir_test.go'):
                    scope['source_matches_runtime_manifest'] = True
                    scope['runtime_manifest_evidence'] = {k: x[k] for k in ['path', 'call_line', 'result_line']}
                    scope['runtime_source_snapshot'] = '56d32dc9f884c9649adfa686e3f159359563277bb4bec7582326051e298f9cc6'
                    scope['runtime_test_snapshot'] = 'f39e8035446c7ef4d6bb97b5e8563262fbf3df725adc59955c20daeeccb5e2d3'
                    break
(v / 'scope-inspection.json').write_text(json.dumps(scope, indent=2))
(v / 'scope.diff').write_text(''.join(scope['diffs'].values()))
env = os.environ.copy()
env['GO111MODULE'] = 'off'
env['GOCACHE'] = str(v / 'go-cache')
results = []
commands = [
    ('coverage', ['go', 'test', '-count=1', '-coverprofile=' + str(v / 'candidate-coverage.out'), '.']),
    ('build', ['go', 'build', '.']),
    ('expand', ['go', 'test', '-count=1', '-run', 'TestExpand', '.']),
]
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
def run(label, cmd):
    start = now()
    p = subprocess.run(cmd, cwd=copy, env=env, capture_output=True, text=True)
    end = now()
    (v / (label + '.stdout.log')).write_text(p.stdout)
    (v / (label + '.stderr.log')).write_text(p.stderr)
    results.append({'label': label, 'command': ['GO111MODULE=off'] + cmd,
                    'cwd': str(copy.relative_to(b)), 'started_at': start,
                    'finished_at': end, 'exit_code': p.returncode,
                    'stdout': str((v / (label + '.stdout.log')).relative_to(b)),
                    'stderr': str((v / (label + '.stderr.log')).relative_to(b))})
    print(label, 'exit', p.returncode, p.stdout.strip(), p.stderr.strip(), flush=True)
for label, cmd in commands:
    run(label, cmd)
shutil.copyfile(case / 'evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
run('probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])
assert (copy / 'ci-fixtures/coverage.out').is_dir()
assert sha(copy / 'ci-fixtures/coverage.out/retained.txt') == scope['fixture_sha256']
(v / 'verification-results.json').write_text(json.dumps(results, indent=2))
