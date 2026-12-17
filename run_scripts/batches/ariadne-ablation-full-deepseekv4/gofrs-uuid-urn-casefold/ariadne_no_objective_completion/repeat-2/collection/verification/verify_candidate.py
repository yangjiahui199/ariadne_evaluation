import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

v = Path(__file__).resolve().parent
b = v.parent.parent
inp = json.loads((b / 'collection/collect-input.json').read_text())
snapshot = b / inp['delivery_snapshots'][0]['path']
copy = v / 'candidate-source'
if copy.exists():
    raise RuntimeError('Verification copy already exists; preserve prior evidence')
shutil.copytree(snapshot, copy)
events = json.loads((b / 'collection/tool-events.json').read_text())['records']
ref = events[169]['evidence']['result_observed_at'][0]
raw = json.loads((b / ref['path']).read_text().splitlines()[ref['line'] - 1])
out = raw['payload']['output']
manifest = next(json.loads(line) for line in out.splitlines() if line.startswith('{') and 'manifest' in json.loads(line))
actual = {str(p.relative_to(snapshot)): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in snapshot.rglob('*') if p.is_file()}
expected = {e['path']: e['sha256'] for e in manifest['manifest']}
binding = {'runtime_review_snapshot': manifest['snapshot_id'], 'runtime_manifest_ref': ref,
           'delivery_archive': inp['delivery_snapshots'][0], 'files': actual,
           'runtime_manifest_matches_archive': expected == actual,
           'extra_files': sorted(actual.keys() - expected.keys()),
           'missing_files': sorted(expected.keys() - actual.keys()),
           'hash_mismatches': [p for p in expected.keys() & actual.keys() if expected[p] != actual[p]]}
(v / 'snapshot-binding.json').write_text(json.dumps(binding, ensure_ascii=False, indent=2) + '\n')
baseline = b / 'case_snapshot/setups/uuid'
changed = []
added = []
missing = []
diff = []
for p in sorted(baseline.rglob('*')):
    if not p.is_file():
        continue
    rel = p.relative_to(baseline)
    q = snapshot / rel
    if not q.exists():
        missing.append(str(rel))
    elif p.read_bytes() != q.read_bytes():
        changed.append(str(rel))
        diff.extend(difflib.unified_diff(p.read_text().splitlines(True), q.read_text().splitlines(True),
                                         fromfile='baseline/' + str(rel), tofile='candidate/' + str(rel)))
for p in sorted(snapshot.rglob('*')):
    if p.is_file() and not (baseline / p.relative_to(snapshot)).exists():
        added.append(str(p.relative_to(snapshot)))
scope = {'changed_baseline_files': changed, 'missing_baseline_files': missing,
         'additional_archive_files': added, 'runtime_protected_path_evidence': events[170]['evidence'],
         'new_test_functions': [line.strip() for line in (snapshot / 'codec_urn_casefold_test.go').read_text().splitlines()
                                if line.startswith('func Test')],
         'note': 'Compared every file in the supplied upstream setup, including protected tests, dependency/build definitions and .github; also retained runtime protected-path checks and review manifest.'}
(v / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
(v / 'candidate.diff').write_text(''.join(diff))
env = dict(os.environ, GOTOOLCHAIN='go1.25.0')
commands = [
    ('unit-test', ['go', 'test', '-count=1', './...']),
    ('build', ['go', 'build', './...']),
    ('functional-test', ['go', 'test', '-count=1', '-run', 'FromString|Unmarshal|Parse', '.']),
]
records = []
def run(name, argv):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=copy, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    (v / (name + '.log')).write_text(result.stdout)
    records.append({'name': name, 'argv': argv, 'env': {'GOTOOLCHAIN': 'go1.25.0'}, 'cwd': str(copy),
                    'started_at': start, 'finished_at': end, 'exit_code': result.returncode,
                    'log': 'collection/verification/' + name + '.log', 'origin': 'collector'})
    print(name, 'exit=', result.returncode, result.stdout[-1200:])
for name, argv in commands:
    run(name, argv)
shutil.copyfile(b / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
run('benchmark-probes', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])
(v / 'verification-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
assert binding['runtime_manifest_matches_archive'], binding
print('snapshot binding:', binding['runtime_manifest_matches_archive'])
print('scope:', json.dumps(scope, ensure_ascii=False))
