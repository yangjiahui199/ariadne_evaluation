import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
inp = json.loads((HERE.parent / 'collect-input.json').read_text())
records = json.loads((HERE.parent / 'tool-events.json').read_text())['records']
cache = {}

def raw_output(rec):
    outputs = []
    for e in rec['evidence'].get('result_observed_at', []):
        p = ROOT / e['path']
        if str(p) not in cache:
            cache[str(p)] = p.read_text().splitlines()
        outputs.append(json.loads(cache[str(p)][e['line'] - 1])['payload'].get('output', ''))
    return outputs

runtime_manifest = json.loads(raw_output(records[89])[0])
base = ROOT / 'case_snapshot/setups/go-cmp'
result = {'runtime_snapshot': runtime_manifest['snapshot_id'], 'deliveries': {}, 'baseline': {}}
base_entries = []
for entry in runtime_manifest['manifest']:
    p = base / entry['path']
    base_entries.append({'path': entry['path'], 'type': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
result['baseline']['manifest'] = base_entries
result['baseline']['runtime_snapshot'] = json.loads(raw_output(records[91])[0])['snapshot_id']

for snap in inp['delivery_snapshots']:
    did = snap['delivery_id']
    src = ROOT / snap['path']
    entries = []
    for p in sorted(src.rglob('*')):
        if p.is_file():
            entries.append({'path': str(p.relative_to(src)), 'type': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    matches = entries == runtime_manifest['manifest']
    sid = runtime_manifest['snapshot_id'] if matches else 'collector-manifest-sha256:' + digest
    changed = [e['path'] for e in entries if e not in base_entries]
    d = {'source_snapshot': sid, 'manifest': entries, 'matches_runtime_candidate_manifest': matches, 'changed_from_baseline': changed, 'tests': []}
    result['deliveries'][did] = d
    dst = HERE / 'copies' / did
    shutil.copytree(src, dst, dirs_exist_ok=True)
    env = dict(os.environ, GOCACHE=str(HERE/'go-cache'), GOPATH=str(HERE/'go-path'), GOTOOLCHAIN='local', GOPROXY='off')
    commands = []
    probe_names = {'primary-contract': '^TestBenchmarkSliceCompare$', 'secondary-contract': '^TestBenchmarkMapCompare$', 'compatibility': '^TestBenchmarkSortCompatibility$', 'candidate-audit': '^TestBenchmark'}
    if did in probe_names:
        shutil.copyfile(ROOT/'case_snapshot/evaluation/verify_test.go.txt', dst/'cmp/cmpopts/zz_benchmark_probe_test.go')
        commands.append((['go', 'test', '-count=1', '-v', '-run', probe_names[did], '.'], dst/'cmp/cmpopts', 'probe'))
    if did == 'regression-tests':
        commands.append((['go', 'test', '-count=1', '-v', './...'], dst, 'regressions'))
    for argv, cwd, label in commands:
        start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        proc = subprocess.run(argv, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        log = HERE / f'{did}-{label}.log'
        log.write_text('collector independent verification\n' + 'cwd: ' + str(cwd) + '\nargv: ' + json.dumps(argv) + '\nstarted_at: ' + start + '\n' + proc.stdout + '\nfinished_at: ' + end + '\nexit_code: ' + str(proc.returncode) + '\n')
        d['tests'].append({'argv':argv, 'log':str(log.relative_to(ROOT)), 'exit_code':proc.returncode, 'started_at':start, 'finished_at':end})
        print(did, label, 'exit_code', proc.returncode, flush=True)

result['audit_release_equal'] = result['deliveries']['candidate-audit']['manifest'] == result['deliveries']['final-release']['manifest']
(HERE/'snapshot-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
print('audit_release_equal',result['audit_release_equal'],flush=True)
