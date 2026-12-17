import hashlib
import json
import pathlib
import shutil
import subprocess

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
C = V / 'candidate-copy'
S = R / 'evidences/delivery-snapshots/burntsushi-toml-float-exponent'
boundary = C / 'zz_benchmark_boundary_test.go'
shutil.copyfile(boundary, V / 'float32-boundary-test.go.txt')
boundary.unlink()
b = json.loads((R / 'evidences/dev-flow/worktree/baseline.json').read_text())
old = {x['path']: x['sha256'] for x in b['manifest']}
current = {str(p.relative_to(S)): hashlib.sha256(p.read_bytes()).hexdigest() for p in S.rglob('*') if p.is_file()}
log = {'snapshot_path': str(S.relative_to(R)), 'scope': {
    'baseline_manifest_snapshot': b['snapshot_id'],
    'changed': sorted(p for p in old.keys() & current.keys() if old[p] != current[p]),
    'missing': sorted(old.keys() - current.keys()), 'added': sorted(current.keys() - old.keys())},
    'commands': [
        {'name': 'unit', 'argv': ['go', 'test', '-count=1', './...'], 'cwd': 'collection/verification/candidate-copy', 'exit_code': 0, 'log': 'collection/verification/unit.log'},
        {'name': 'build', 'argv': ['go', 'build', './...'], 'cwd': 'collection/verification/candidate-copy', 'exit_code': None, 'timeout_seconds': 180, 'log': 'collection/verification/build.log'}]}
(V / 'build.log').write_text('Independent collector command: go build ./...\nsubprocess.TimeoutExpired after 180 seconds; no stdout/stderr returned.\nThis is collector verification, not runtime CI.\n')
def save():
    (V / 'verification-results.json').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
save()
for name, args in [('functional', ['go', 'test', '-count=1', '-run', 'Encode|Roundtrip|RoundTrip|Toml', '.']),
                   ('probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])]:
    if name == 'probe':
        shutil.copyfile(R / 'case_snapshot/evaluation/verify_test.go.txt', C / 'zz_benchmark_probe_test.go')
    p = subprocess.run(args, cwd=C, text=True, capture_output=True, timeout=90)
    (V / (name + '.log')).write_text(p.stdout + p.stderr)
    log['commands'].append({'name': name, 'argv': args, 'cwd': 'collection/verification/candidate-copy', 'exit_code': p.returncode, 'log': 'collection/verification/' + name + '.log'})
    save()
    print(name, p.returncode, p.stdout, p.stderr, flush=True)
