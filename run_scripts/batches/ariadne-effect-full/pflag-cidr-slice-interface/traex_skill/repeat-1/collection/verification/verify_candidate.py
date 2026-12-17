import json
import pathlib
import shutil
import subprocess
import datetime
import hashlib
import difflib
import os

OUT = pathlib.Path(__file__).resolve().parent
ROOT = OUT.parents[1]
source = ROOT / 'evidences/delivery-snapshots/pflag-cidr-slice-interface'
baseline = ROOT / 'case_snapshot/setups/pflag'
copy = OUT / 'candidate-copy'
if copy.exists():
    raise SystemExit('candidate-copy already exists; refusing to overwrite')
shutil.copytree(source, copy, symlinks=True)
def files(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
a, b = files(baseline), files(source)
scope = {'baseline': str(baseline.relative_to(ROOT)), 'candidate': str(source.relative_to(ROOT)), 'modified': sorted(p for p in a.keys() & b.keys() if a[p] != b[p]), 'added': sorted(b.keys() - a.keys()), 'removed': sorted(a.keys() - b.keys()), 'baseline_hashes': a, 'candidate_hashes': b}
scope['scope_passed'] = scope['modified'] == ['ipnet_slice.go'] and not scope['removed'] and all(p.endswith('_test.go') for p in scope['added'])
(OUT / 'scope-inspection.json').write_text(json.dumps(scope, indent=2))
with (OUT / 'candidate.diff').open('w') as f:
    for p in scope['modified'] + scope['added']:
        before = (baseline / p).read_text().splitlines(True) if p in a else []
        f.writelines(difflib.unified_diff(before, (source / p).read_text().splitlines(True), fromfile='baseline/' + p, tofile='candidate/' + p))
env = dict(os.environ)
for key, name in [('GOCACHE', 'go-cache'), ('GOMODCACHE', 'go-mod-cache'), ('GOTMPDIR', 'go-tmp')]:
    path = OUT / name; path.mkdir(exist_ok=True); env[key] = str(path)
env['GOTOOLCHAIN'] = 'local'
def run(name, args):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(args, cwd=copy, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ended = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = OUT / (name + '.log')
    log.write_text('command: ' + ' '.join(args) + '\ncwd: ' + str(copy) + '\nstarted_at: ' + started + '\n' + result.stdout + '\nexit_code: ' + str(result.returncode) + '\nfinished_at: ' + ended + '\n')
    return {'name': name, 'argv': args, 'started_at': started, 'finished_at': ended, 'exit_code': result.returncode, 'log': str(log.relative_to(ROOT)), 'named_passes': [line for line in result.stdout.splitlines() if line.startswith('--- PASS:')]}
results = []
for name, args in [('go-version', ['go', 'version']), ('regression-all', ['go', 'test', '-count=1', './...']), ('build', ['go', 'build', './...']), ('regression-ipnet', ['go', 'test', '-count=1', '-v', '-run', 'IPNet', '.'])]:
    results.append(run(name, args))
shutil.copyfile(ROOT / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
results.append(run('benchmark-probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']))
(OUT / 'verification-results.json').write_text(json.dumps({'origin': 'collector', 'source_snapshot_path': str(source.relative_to(ROOT)), 'scope_passed': scope['scope_passed'], 'results': results}, indent=2))
print(json.dumps({'scope': {k: scope[k] for k in ['modified', 'added', 'removed', 'scope_passed']}, 'results': results}, ensure_ascii=False, indent=2))
