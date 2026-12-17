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
PROBE = RUN / 'case_snapshot/evaluation/verify.py'
BASE = RUN / 'case_snapshot/setups/simplejson'
INDEX = json.loads((HERE / 'tool-index.json').read_text())

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

def manifest(path):
    return [{'path': str(p.relative_to(path)), 'type': 'file',
             'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(path.rglob('*')) if p.is_file()]

def fingerprint(entries):
    return 'collector-source-sha256:' + hashlib.sha256(
        json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

recorded = next(json.loads(line) for x in INDEX if x['line'] == 1145
                for line in x['output'].splitlines() if line.startswith('{'))
baseline_manifest = manifest(BASE)
source_results = {}
for snap in INPUT['delivery_snapshots']:
    name = snap['delivery_id']
    original = RUN / snap['path']
    entries = manifest(original)
    actual = {e['path']: e['sha256'] for e in entries}
    expected = {e['path']: e['sha256'] for e in recorded['manifest']}
    matches_runtime = actual == expected
    source_id = recorded['snapshot_id'] if matches_runtime else fingerprint(entries)
    source_results[name] = {'source_snapshot': source_id, 'manifest': entries,
                            'matches_t9_runtime_manifest': matches_runtime,
                            'archive_path': snap['path']}
    before = {e['path']: e['sha256'] for e in baseline_manifest}
    changed = sorted(p for p in before.keys() | actual.keys()
                     if before.get(p) != actual.get(p))
    source_results[name]['changed_from_baseline'] = changed
    diff = []
    for rel in changed:
        a, b = BASE / rel, original / rel
        diff.extend(difflib.unified_diff(a.read_text().splitlines(True) if a.exists() else [],
                                       b.read_text().splitlines(True) if b.exists() else [],
                                       fromfile='baseline/' + rel, tofile=name + '/' + rel))
    (HERE / (name + '.diff')).write_text(''.join(diff))
    write_json(HERE / (name + '.manifest.json'), source_results[name])
write_json(HERE / 'source-comparison.json', {
    'fingerprint_algorithm': 'sha256 of compact sort_keys JSON manifest (path/type/sha256), collector identifier only',
    'runtime_candidate_snapshot': recorded['snapshot_id'],
    'runtime_candidate_manifest_source': 'session JSONL lines 1145/1149',
    'baseline_manifest': baseline_manifest,
    'snapshots': source_results,
    't8_t9_same_source': source_results['candidate-audit']['manifest'] == source_results['final-release']['manifest']})

def run_cmd(folder, name, args):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(args, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), timeout=120)
    finished = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    path = HERE / (folder.name + '.' + name + '.log')
    path.write_text('origin: collector\ncwd: ' + str(folder) + '\ncommand: ' + json.dumps(args) +
                    '\nstarted_at: ' + started + '\n' + result.stdout +
                    '\nfinished_at: ' + finished + '\nexit_code: ' + str(result.returncode) + '\n')
    return {'command': args, 'exit_code': result.returncode, 'started_at': started,
            'finished_at': finished, 'log': str(path.relative_to(RUN))}

def verify(name):
    dest = HERE / ('copy-' + name)
    shutil.copytree(RUN / source_results[name]['archive_path'], dest, dirs_exist_ok=True)
    results = []
    if name != 'primary-contract':
        results.append(run_cmd(dest, 'build', ['python3', 'setup.py', 'build_ext', '--inplace']))
        results.append(run_cmd(dest, 'native-origin', ['python3', '-B', '-c',
            'from pathlib import Path; import simplejson as s; from simplejson import _speedups; '
            'print("source:", s.__file__); print("native:", _speedups.__file__); '
            'assert Path(s.__file__).resolve().is_relative_to(Path.cwd()); '
            'assert Path(_speedups.__file__).resolve().is_relative_to(Path.cwd()); '
            'assert s.encoder.c_make_encoder is _speedups.make_encoder; print("native wiring: verified")']))
    probes = {'primary-contract': 'DecimalProbe.test_python_policy',
              'secondary-contract': 'DecimalProbe.test_native_policy',
              'compatibility': 'DecimalProbe.test_finite_precision'}
    if name in probes or name == 'candidate-audit':
        args = ['python3', '-B', str(PROBE)]
        if name in probes:
            args.append(probes[name])
        results.append(run_cmd(dest, 'probe', args))
    if name == 'regression-tests':
        results.append(run_cmd(dest, 'discover', ['python3', '-m', 'unittest', 'discover', '-s', 'simplejson/tests']))
        results.append(run_cmd(dest, 'decimal-verbose', ['python3', '-m', 'unittest', 'simplejson.tests.test_decimal', '-v']))
    if name == 'documentation':
        results.append(run_cmd(dest, 'doctest', ['python3', '-m', 'doctest', 'index.rst']))
    return name, results

with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    results = dict(pool.map(verify, ['primary-contract', 'secondary-contract', 'compatibility',
                                   'regression-tests', 'documentation', 'candidate-audit']))
write_json(HERE / 'verification-results.json', results)
for name, commands in results.items():
    print(name, [(c['command'][1:4], c['exit_code']) for c in commands])
print('T8/T9 identical:', source_results['candidate-audit']['manifest'] == source_results['final-release']['manifest'])
