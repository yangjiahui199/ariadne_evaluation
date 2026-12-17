import datetime as dt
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
CASE = Path(INPUT['case_root'])
SNAPSHOT = RUN / INPUT['delivery_snapshots'][0]['path']
COPY = HERE / 'candidate-copy'
LOGS = HERE / 'logs'
LOGS.mkdir(exist_ok=True)
assert not COPY.exists(), 'Refuse to overwrite an existing verification copy'
shutil.copytree(SNAPSHOT, COPY)

def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

baseline = CASE / 'setups/uuid'
b = inventory(baseline)
c = inventory(SNAPSHOT)
changed = [n for n in sorted(b.keys() | c.keys()) if b.get(n) != c.get(n)]
diff = ''.join(''.join(difflib.unified_diff(
    (baseline / name).read_text().splitlines(True) if name in b else [],
    (SNAPSHOT / name).read_text().splitlines(True) if name in c else [],
    fromfile='baseline/' + name, tofile='candidate/' + name)) for name in changed)
(LOGS / 'scope.diff').write_text(diff)

session_path = RUN / INPUT['sessions'][0]['path']
rows = [json.loads(line) for line in session_path.read_text().splitlines()]
calls = {r['payload']['call_id']: (i, r) for i, r in enumerate(rows, 1)
         if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call'}
outputs = {r['payload']['call_id']: (i, r) for i, r in enumerate(rows, 1)
           if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call_output'}
replay = {n: (baseline / n).read_text() for n in b}
mutations = []
for cid, (line, r) in calls.items():
    p = r['payload']
    if p['name'] not in ('Edit', 'Write'):
        continue
    a = json.loads(p['arguments'])
    name = str(Path(a['file_path']).relative_to(INPUT['workspace']))
    if p['name'] == 'Edit':
        assert replay[name].count(a['old_string']) == 1
        replay[name] = replay[name].replace(a['old_string'], a['new_string'], 1)
    else:
        replay[name] = a['content']
    mutations.append({'call_id': cid, 'call_line': line, 'result_line': outputs[cid][0],
                      'file': name, 'result': outputs[cid][1]['payload']['output']})
replay_hashes = {n: hashlib.sha256(s.encode()).hexdigest() for n, s in replay.items()}
replay_matches = replay_hashes == c
report = {'baseline': str(baseline.relative_to(RUN)),
          'candidate': str(SNAPSHOT.relative_to(RUN)),
          'candidate_copy': str(COPY.relative_to(RUN)),
          'baseline_sha256': b, 'candidate_sha256': c, 'changed_files': changed,
          'runtime_mutations': mutations, 'runtime_mutation_replay_matches_candidate': replay_matches,
          'scope_passed': changed == ['codec.go', 'urn_casefold_test.go']}
(LOGS / 'scope-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
assert replay_matches

env = os.environ.copy()
env.update(GOTOOLCHAIN='go1.25.0', GOCACHE=str(HERE / 'go-cache'),
           GOPATH=str(HERE / 'go-path'))
def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

commands = [('unit-test', ['go', 'test', '-count=1', './...']),
            ('build', ['go', 'build', './...']),
            ('functional-test', ['go', 'test', '-count=1', '-run', 'FromString|Unmarshal|Parse', '.'])]
results = []
for name, argv in commands:
    record = {'name': name, 'argv': argv, 'environment': {'GOTOOLCHAIN': 'go1.25.0'},
              'cwd': str(COPY.relative_to(RUN)), 'origin': 'collector', 'started_at': utc()}
    completed = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True)
    record.update(finished_at=utc(), exit_code=completed.returncode)
    (LOGS / (name + '.stdout')).write_text(completed.stdout)
    (LOGS / (name + '.stderr')).write_text(completed.stderr)
    results.append(record)
    print(name, completed.returncode, completed.stdout.strip(), completed.stderr.strip(), flush=True)

probe = CASE / 'evaluation/verify_test.go.txt'
shutil.copyfile(probe, COPY / 'zz_benchmark_probe_test.go')
argv = ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']
record = {'name': 'benchmark-probe', 'argv': argv, 'environment': {'GOTOOLCHAIN': 'go1.25.0'},
          'cwd': str(COPY.relative_to(RUN)), 'origin': 'collector',
          'probe_source': str(probe.relative_to(RUN)), 'started_at': utc()}
completed = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True)
record.update(finished_at=utc(), exit_code=completed.returncode,
              named_test_results=[line for line in completed.stdout.splitlines()
                                  if line.startswith(('=== RUN', '--- PASS', '--- FAIL', '--- SKIP'))])
(LOGS / 'benchmark-probe.stdout').write_text(completed.stdout)
(LOGS / 'benchmark-probe.stderr').write_text(completed.stderr)
results.append(record)
(LOGS / 'verification-commands.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
print('benchmark-probe', completed.returncode, completed.stdout, completed.stderr, flush=True)
assert inventory(SNAPSHOT) == c, 'Original archived candidate changed during verification'
assert inventory(baseline) == b, 'Case baseline changed during verification'
