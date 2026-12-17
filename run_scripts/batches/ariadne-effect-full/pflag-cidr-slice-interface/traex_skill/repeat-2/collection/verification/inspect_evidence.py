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
ENTRY = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(ENTRY['run_dir'])
S = Path(ENTRY['case_root'])
session = R / ENTRY['sessions'][0]['path']
rows = [json.loads(line) for line in session.open()]

def stamp(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

outputs = {}
events = {}
for n, x in enumerate(rows, 1):
    p = x['payload']
    if x['type'] == 'response_item' and p.get('type') == 'function_call_output':
        outputs[p['call_id']] = (n, x)
    if x['type'] == 'event_msg' and p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
        events[p['item']['id']] = (n, x)

calls = []
for n, x in enumerate(rows, 1):
    p = x['payload']
    if x['type'] != 'response_item' or p.get('type') != 'function_call':
        continue
    on, ox = outputs.get(p['call_id'], (None, {}))
    en, ex = events.get(p['call_id'], (None, {}))
    ep = ex.get('payload', {})
    item = ep.get('item', {})
    out = ox.get('payload', {}).get('output', '')
    parsed = []
    for line in out.splitlines():
        try:
            j = json.loads(line)
            if isinstance(j, dict):
                parsed.append(j)
        except ValueError:
            pass
    calls.append(dict(call_id=p['call_id'], name=p['name'], arguments=json.loads(p['arguments']),
        call_line=n, output_line=on, event_line=en, called_at=x['timestamp'],
        observed_at=ox.get('timestamp'),
        execution_started_at=stamp(ep['started_at_ms']) if ep.get('started_at_ms') is not None else None,
        execution_finished_at=stamp(ep['completed_at_ms']) if ep.get('completed_at_ms') is not None else None,
        exit_code=item.get('exit_code'), execution_status=item.get('status'), duration=item.get('duration'),
        output=out, json_responses=parsed))

tasks = []
for p in sorted((R / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    task = json.loads(p.read_text())
    tid = task['id']
    tc = [c for c in calls if any(j.get('id') == tid for j in c['json_responses'])]
    observations = [(c, j) for c in tc for j in c['json_responses'] if j.get('id') == tid]
    terminals = [(c, j) for c, j in observations if j.get('status') in ('succeeded', 'failed', 'canceled')]
    full = [(c, j) for c, j in terminals if j.get('finished_at')]
    tasks.append(dict(task_file=str(p.relative_to(R)), task_id=tid, kind=task['kind'],
        creation=next((c for c in tc if ' create ' in c['arguments'].get('command', '')), None),
        first_terminal=terminals[0] if terminals else None,
        terminal_details=full[0] if full else None,
        latest_observation=observations[-1] if observations else None,
        wait_calls=[c for c in tc if re.search(r'\bsleep\s+\d+', c['arguments'].get('command', ''))]))
usage = [(n, x) for n, x in enumerate(rows, 1) if x['type'] == 'token_usage_record']
usage_sum = {k: sum(x['payload']['usage'].get(k, 0) for n, x in usage) for k in usage[-1][1]['payload']['thread_token_usage']}
audit = dict(session_path=str(session.relative_to(R)), session_lines=len(rows), calls=calls, tasks=tasks,
    tool_counts=dict(collections.Counter(c['name'] for c in calls)), usage_record_count=len(usage),
    usage_unique_count=len(set((x['payload']['session_id'], x['payload']['response_id']) for n, x in usage)),
    usage_sum=usage_sum, final_usage=usage[-1][1]['payload']['thread_token_usage'])
(V / 'evidence-index.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

source = R / ENTRY['delivery_snapshots'][0]['path']
baseline = S / 'setups/pflag'
before = manifest(source)
base = manifest(baseline)
changed = sorted(k for k in before.keys() & base.keys() if before[k] != base[k])
added = sorted(before.keys() - base.keys())
removed = sorted(base.keys() - before.keys())
scope = dict(source_path=str(source.relative_to(R)), baseline_path=str(baseline.relative_to(R)),
    source_files=before, baseline_files=base, changed=changed, added=added, removed=removed,
    scope_passed=changed == ['ipnet_slice.go'] and not removed and all(k.endswith('_test.go') for k in added))
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
for root, name in [(source, 'candidate-copy'), (baseline, 'baseline-copy')]:
    dest = V / name
    if dest.exists():
        raise RuntimeError(f'Existing verification copy: {dest}')
    shutil.copytree(root, dest, symlinks=True)

env = os.environ.copy()
for key, name in [('GOCACHE', 'go-cache'), ('GOMODCACHE', 'go-mod-cache'), ('GOTMPDIR', 'go-tmp')]:
    dest = V / name
    dest.mkdir(exist_ok=True)
    env[key] = str(dest)
logs = V / 'logs'
logs.mkdir(exist_ok=True)
checks = []

def run(name, argv, cwd):
    start = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(argv, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    end = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = logs / (name + '.log')
    log.write_text('command: ' + json.dumps(argv) + '\ncwd: ' + str(cwd) + '\ncollector_started_at: ' + start + '\n' + proc.stdout + '\nexit_code: ' + str(proc.returncode) + '\ncollector_finished_at: ' + end + '\n')
    checks.append(dict(name=name, command=argv, cwd=str(cwd), exit_code=proc.returncode,
        log=str(log.relative_to(R)), started_at=start, finished_at=end))
    (V / 'verification-results.json').write_text(json.dumps(checks, indent=2) + '\n')
    print(name, 'exit_code', proc.returncode, flush=True)
    return proc

candidate = V / 'candidate-copy'
version = run('dev-sim-version', ['dev_sim', '--version', '--json'], candidate)
if json.loads(version.stdout)['version'] != '0.2.9':
    raise RuntimeError('Collector snapshot client differs from recorded runtime version')
for name in ['candidate', 'baseline']:
    root = V / (name + '-copy')
    result = run(name + '-snapshot', ['dev_sim', 'snapshot', '.', '--project-root', str(root), '--exclude', '.trae', '--exclude', 'artifacts', '--manifest', '--json'], root)
    (V / (name + '-snapshot.json')).write_text(result.stdout)
run('go-version', ['go', 'version'], candidate)
run('unit-regression', ['go', 'test', '-count=1', './...'], candidate)
run('build', ['go', 'build', './...'], candidate)
run('ipnet-regression', ['go', 'test', '-count=1', '-run', 'IPNet', '.', '-v'], candidate)
shutil.copyfile(S / 'evaluation/verify_test.go.txt', candidate / 'zz_benchmark_probe_test.go')
run('benchmark-probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'], candidate)
after = manifest(source)
assert after == before, 'Original delivery snapshot changed'
assert manifest(baseline) == base, 'Original case baseline changed'
(V / 'readonly-check.json').write_text(json.dumps(dict(delivery_unchanged=True, baseline_unchanged=True,
    probe_sha256=hashlib.sha256((candidate / 'zz_benchmark_probe_test.go').read_bytes()).hexdigest()), indent=2) + '\n')
print('scope', changed, added, removed, flush=True)
print('tokens', usage_sum, 'cumulative_match', usage_sum == audit['final_usage'], flush=True)
for t in tasks:
    full = t['terminal_details']
    print(t['task_id'], 'created', t['creation']['call_line'], 'terminal', full[0]['output_line'] if full else None,
        'waits', len(t['wait_calls']), flush=True)
