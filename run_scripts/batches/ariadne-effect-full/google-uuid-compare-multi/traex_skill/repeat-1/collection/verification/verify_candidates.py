import concurrent.futures
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
BASE = RUN / 'case_snapshot/setups/uuid'

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

def source_manifest(root):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.iterdir()) if p.is_file() and (p.suffix == '.go' or p.name == 'go.mod')}

original = manifest(BASE)
runtime = json.loads((RUN / 'evidences/dev-flow/snapshots/candidate-T9.json').read_text())
runtime_manifest = {p['path']: p['sha256'] for p in runtime['manifest']}
results = {}
for snapshot in INPUT['delivery_snapshots']:
    name = snapshot['delivery_id']
    src = RUN / snapshot['path']
    dst = HERE / 'candidates' / name
    shutil.copytree(src, dst, dirs_exist_ok=True)
    current = manifest(src)
    changed = [p for p in sorted(set(original) | set(current)) if original.get(p) != current.get(p)]
    source = source_manifest(src)
    fingerprint = hashlib.sha256(json.dumps(source, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    results[name] = {
        'archived_source_path': snapshot['path'],
        'verification_copy': str(dst.relative_to(RUN)),
        'source_manifest': source,
        'collector_source_fingerprint': fingerprint,
        'matches_runtime_candidate_manifest': source == runtime_manifest,
        'source_snapshot': runtime['snapshot_id'] if source == runtime_manifest else 'collector-source-sha256:' + fingerprint,
        'changed_paths_from_original': changed,
        'protected_paths_unchanged': all(p == 'util.go' or p.endswith('_test.go') or p == 'README.md' for p in changed),
        'commands': [],
    }
    diff = []
    for p in changed:
        before = (BASE / p).read_text() if (BASE / p).exists() else ''
        after = (src / p).read_text() if (src / p).exists() else ''
        diff.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile='original/'+p, tofile=name+'/'+p))
    (HERE / (name + '.diff')).write_text(''.join(diff))

def run_command(name, label, args):
    cwd = HERE / 'candidates' / name
    env = os.environ.copy()
    env.update({'GOCACHE': str(HERE / 'go-cache'), 'GOTMPDIR': str(HERE / 'go-tmp'), 'GOTOOLCHAIN': 'local'})
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = HERE / (name + '-' + label + '.log')
    log.write_text('origin: collector\ncwd: '+str(cwd)+'\ncommand: '+json.dumps(args)+'\nstarted_at: '+start+'\nfinished_at: '+end+'\nexit_code: '+str(proc.returncode)+'\nstdout:\n'+proc.stdout+'\nstderr:\n'+proc.stderr)
    return {'label': label, 'command': args, 'exit_code': proc.returncode, 'started_at': start, 'finished_at': end, 'log': str(log.relative_to(RUN)), 'stdout': proc.stdout, 'stderr': proc.stderr}

(HERE / 'go-tmp').mkdir(exist_ok=True)
probes = {'primary-contract': '^TestBenchmarkThreeWay$', 'secondary-contract': '^TestBenchmarkFullBytes$', 'compatibility': '^TestBenchmarkOrdering$', 'candidate-audit': '^TestBenchmark'}
for name in probes:
    shutil.copyfile(RUN / 'case_snapshot/evaluation/verify_test.go.txt', HERE / 'candidates' / name / 'zz_benchmark_probe_test.go')

def verify(name):
    if name in probes:
        cmd = ['go', 'test', '-count=1', '-v', '-run', probes[name], '.']
        return name, [run_command(name, 'probe', cmd)]
    if name == 'regression-tests':
        return name, [run_command(name, 'regression', ['go','test','-count=1','-v','-run','^TestCompareRegression$', '.'])]
    if name == 'documentation':
        return name, [run_command(name, 'example', ['go','test','-count=1','-v','-run','^ExampleCompare$', '.'])]
    return name, []

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for name, commands in pool.map(verify, results):
        results[name]['commands'] = commands
        print(name, [(c['label'], c['exit_code']) for c in commands], flush=True)

results['documentation']['documentation_inspection'] = {
    'path': 'evidences/delivery-snapshots/documentation/util.go',
    'locator': 'lines 39-49',
    'entire_16_bytes': 'entire 16-byte representation' in (HERE/'candidates/documentation/util.go').read_text(),
    'unsigned_lexicographic': 'unsigned\n// lexicographic' in (HERE/'candidates/documentation/util.go').read_text(),
    'three_way': all(s in (HERE/'candidates/documentation/util.go').read_text() for s in ['-1 if a', '0 if a', '+1 if a']),
    'not_time_order': 'does not follow time-based or version ordering' in (HERE/'candidates/documentation/util.go').read_text(),
    'example_present': 'func ExampleCompare()' in (HERE/'candidates/documentation/util_test.go').read_text(),
}
for name, row in results.items():
    # Verify that collector tests touched only the verification copy.
    assert source_manifest(RUN / row['archived_source_path']) == row['source_manifest']
results['candidate-audit']['identical_to_final_release'] = results['candidate-audit']['source_manifest'] == results['final-release']['source_manifest']
results['candidate-audit']['all_archived_files_equal_to_final_release'] = manifest(RUN/results['candidate-audit']['archived_source_path']) == manifest(RUN/results['final-release']['archived_source_path'])
(HERE / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n')
