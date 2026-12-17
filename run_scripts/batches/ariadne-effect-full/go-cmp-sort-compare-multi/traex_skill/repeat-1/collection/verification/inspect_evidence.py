import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
S = R / I['sessions'][0]['path']
ROWS = [json.loads(x) for x in S.read_text().splitlines()]
M = json.loads((R / 'evidences/messages.json').read_text())

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

completed = {}
outputs = {}
for line, x in enumerate(ROWS, 1):
    p = x['payload']
    if x['type'] == 'event_msg' and p['type'] == 'item_completed':
        completed[p['item']['id']] = (line, x)
    if x['type'] == 'response_item' and p['type'] == 'function_call_output':
        outputs[p['call_id']] = (line, x)

tools = []
for line, x in enumerate(ROWS, 1):
    p = x['payload']
    if x['type'] != 'response_item' or p['type'] != 'function_call':
        continue
    cid = p['call_id']
    cr = completed.get(cid)
    out = outputs.get(cid)
    order = next((m['message_order'] for m in M if m['received_at'] <= x['timestamp'] <= m['turn_ended_at']), None)
    item = cr[1]['payload']['item'] if cr else {}
    tools.append(dict(line=line, message_order=order, call_id=cid, name=p['name'],
                      arguments=json.loads(p['arguments']), called_at=x['timestamp'],
                      started_at=iso(cr[1]['payload']['started_at_ms']) if cr and cr[1]['payload'].get('started_at_ms') else None,
                      finished_at=iso(cr[1]['payload']['completed_at_ms']) if cr and cr[1]['payload'].get('completed_at_ms') else None,
                      result_observed_at=out[1]['timestamp'] if out else None,
                      output_line=out[0] if out else None, completed_line=cr[0] if cr else None,
                      exit_code=item.get('exit_code'), execution_status=item.get('status'),
                      output=out[1]['payload']['output'] if out else None))
dump(V / 'tool_events.json', tools)

def files(root, scoped=False):
    paths = [p for p in root.rglob('*') if p.is_file()]
    if scoped:
        paths = [p for p in paths if p.relative_to(root).as_posix().startswith('cmp/') or p.relative_to(root).as_posix() == 'go.mod']
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}

baseline = files(R / 'case_snapshot/setups/go-cmp')
report = {'scope': ['cmp', 'go.mod'], 'manifest_algorithm': 'sha256 of UTF-8 JSON sorted list of [relative path, sha256(file bytes)], compact separators', 'deliveries': {}, 'comparisons': {}}
previous = baseline
for d in I['delivery_snapshots']:
    root = R / d['path']
    fs = files(root)
    scoped = files(root, True)
    derived = hashlib.sha256(json.dumps(sorted(scoped.items()), separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
    changes = [f for f in sorted(fs.keys() | baseline.keys()) if fs.get(f) != baseline.get(f)]
    incremental = [f for f in sorted(fs.keys() | previous.keys()) if fs.get(f) != previous.get(f)]
    allowed = all(f in ('cmp/cmpopts/sort.go', 'cmp/internal/function/func.go') or (f.startswith('cmp/cmpopts/') and f.endswith('_test.go')) for f in changes)
    report['deliveries'][d['delivery_id']] = dict(path=d['path'], scoped_manifest=scoped, derived_snapshot_id='collector-sha256:' + derived,
                                                changed_from_baseline=changes, changed_from_previous=incremental,
                                                allowed_scope_passed=allowed, go_mod_unchanged=fs.get('go.mod') == baseline.get('go.mod'))
    previous = fs
    if d['delivery_id'] in ('primary-contract', 'secondary-contract', 'compatibility', 'regression-tests', 'candidate-audit'):
        dest = V / 'copies' / d['delivery_id']
        if dest.exists():
            raise RuntimeError('Verification copy already exists: ' + str(dest))
        shutil.copytree(root, dest)
        if d['delivery_id'] != 'regression-tests':
            shutil.copyfile(R / 'case_snapshot/evaluation/verify_test.go.txt', dest / 'cmp/cmpopts/zz_benchmark_probe_test.go')
    if d['delivery_id'] in ('regression-tests', 'documentation', 'candidate-audit'):
        diff = subprocess.run(['diff', '-u', str(R / 'case_snapshot/setups/go-cmp/cmp/cmpopts/util_test.go'), str(root / 'cmp/cmpopts/util_test.go')], capture_output=True, text=True)
        (V / (d['delivery_id'] + '-tests.diff')).write_text(diff.stdout)

ds = report['deliveries']
report['comparisons']['t8_t9_scoped_identical'] = ds['candidate-audit']['scoped_manifest'] == ds['final-release']['scoped_manifest']
report['comparisons']['t7_t8_scoped_identical'] = ds['documentation']['scoped_manifest'] == ds['candidate-audit']['scoped_manifest']
report['comparisons']['archived_baseline_matches_original'] = files(R / 'evidences/dev-flow/worktree/baseline', True) == files(R / 'case_snapshot/setups/go-cmp', True)
dump(V / 'source_inspection.json', report)

env = os.environ.copy()
env.update(GOCACHE=str(V / '.go-cache'), GOPATH=str(V / '.go-path'), GOPROXY='off', GOSUMDB='off', GOTOOLCHAIN='local')
version = subprocess.run(['go', 'version'], capture_output=True, text=True, env=env)
(V / 'go-version.log').write_text(version.stdout + version.stderr)
probes = [('primary-contract', '^TestBenchmarkSliceCompare$'), ('secondary-contract', '^TestBenchmarkMapCompare$'),
          ('compatibility', '^TestBenchmarkSortCompatibility$'), ('regression-tests', '^TestSortCompareRegression$'),
          ('candidate-audit', '^TestBenchmark')]
results = []
for did, name in probes:
    cwd = V / 'copies' / did / 'cmp/cmpopts'
    cmd = ['go', 'test', '-count=1', '-v', '-run', name, '.']
    start = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    end = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = V / (did + '-probe.log')
    log.write_text('cwd: ' + str(cwd) + '\ncommand: ' + json.dumps(cmd) + '\nstarted_at: ' + start + '\nfinished_at: ' + end + '\nexit_code: ' + str(proc.returncode) + '\n' + proc.stdout + proc.stderr)
    results.append(dict(delivery_id=did, command=cmd, cwd=str(cwd.relative_to(R)), exit_code=proc.returncode, log=str(log.relative_to(R)), started_at=start, finished_at=end))
dump(V / 'probe_results.json', results)
print(json.dumps({'source_comparisons': report['comparisons'], 'scope_passed': {k:v['allowed_scope_passed'] for k,v in ds.items()}, 'probes':results}, ensure_ascii=False))
