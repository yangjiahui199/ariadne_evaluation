import collections
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
def load(p):
    return json.loads((B / p).read_text())

records = load('collection/tool-events.json')['records']
cache = {}
def raw(ref):
    p = ref['path']
    if p not in cache:
        cache[p] = (B / p).read_text().splitlines()
    return json.loads(cache[p][ref['line'] - 1])
def output(e):
    return '\n'.join(str(raw(ref)['payload'].get('output', '')) for ref in e['evidence'].get('result_observed_at', []))

audit = {'tool_records': len(records), 'reference_errors': [], 'conflicts': [], 'command_time_checks': [], 'session_coverage': [], 'wait_commands': []}
for i, e in enumerate(records):
    for field, refs in e['evidence'].items():
        for ref in refs:
            try:
                d = raw(ref)
            except Exception as ex:
                audit['reference_errors'].append([i, field, ref, str(ex)])
    if e['conflicts']:
        audit['conflicts'].append([i, e['conflicts']])
    # Verify the indexed command interval against the original CommandExecution.
    for ref in e['evidence'].get('started_at', []):
        d = raw(ref)
        p = d.get('payload', {})
        if p.get('type') == 'item_completed':
            audit['command_time_checks'].append({'record_index': i, 'raw_ref': ref, 'payload': p})
    if re.search(r'\bsleep\s+\d+', e['command']):
        audit['wait_commands'].append({'record_index': i, 'session_id': e['session_id'], 'command': e['command'], 'started_at': e['started_at'], 'finished_at': e['finished_at'], 'observed_at': e['result_observed_at'], 'status': e['status'], 'exit_code': e['exit_code'], 'output_tail': output(e)[-400:]})

for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    ds = [json.loads(l) for l in p.read_text().splitlines()]
    calls = {d['payload']['call_id'] for d in ds if d.get('payload', {}).get('type') == 'function_call'}
    outputs = {d['payload']['call_id'] for d in ds if d.get('payload', {}).get('type') == 'function_call_output'}
    usage = [d for d in ds if d['type'] == 'token_usage_record']
    audit['session_coverage'].append({'path': str(p.relative_to(B)), 'lines': len(ds), 'calls': len(calls), 'outputs': len(outputs), 'unpaired_calls': sorted(calls - outputs), 'unpaired_outputs': sorted(outputs - calls), 'usage_records': len(usage)})

source = B / 'evidences/delivery-snapshots/humanize-distant-time'
copy = V / 'candidate-copy'
if not copy.exists():
    shutil.copytree(source, copy)
shutil.copy2(B / 'case_snapshot/evaluation/verify.py', V / 'case-verify.py')
env = dict(os.environ, PYTHONPATH=str(copy / 'src'), PYTHONDONTWRITEBYTECODE='1')
commands = [
    ('case-probes', ['python3', str(V / 'case-verify.py')]),
    ('candidate-regression', ['python3', '-m', 'pytest', '-q', 'tests/test_time.py', 'tests/test_number.py', '-o', 'cache_dir=' + str(V / 'pytest-cache')]),
]
results = []
for name, command in commands:
    r = subprocess.run(command, cwd=copy, env=env, capture_output=True, text=True)
    (V / (name + '.stdout')).write_text(r.stdout)
    (V / (name + '.stderr')).write_text(r.stderr)
    results.append({'name': name, 'argv': command, 'cwd': str(copy.relative_to(B)), 'exit_code': r.returncode, 'stdout': str((V / (name + '.stdout')).relative_to(B)), 'stderr': str((V / (name + '.stderr')).relative_to(B))})

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
baseline = B / 'case_snapshot/setups/humanize'
base_files = {str(p.relative_to(baseline)): digest(p) for p in baseline.rglob('*') if p.is_file()}
candidate_files = {str(p.relative_to(source)): digest(p) for p in source.rglob('*') if p.is_file() and not any(x in p.parts for x in ['__pycache__', '.pytest_cache'])}
scope = {'changed': [p for p in base_files if p in candidate_files and base_files[p] != candidate_files[p]], 'removed': sorted(base_files.keys() - candidate_files.keys()), 'added': sorted(candidate_files.keys() - base_files.keys()), 'candidate_hashes': {p: candidate_files[p] for p in ['src/humanize/time.py', 'tests/test_time.py']}}
manifest = load('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_snapshot_current.json')
scope['review_manifest_match'] = all(candidate_files.get(e['path']) == e['sha256'] for e in manifest['manifest'])
scope['regression_tests_only_added'] = (len((source / 'tests/test_time.py').read_text().splitlines()) - len((baseline / 'tests/test_time.py').read_text().splitlines()) == 37)
scope['allowed_changes'] = sorted(scope['changed']) == ['src/humanize/time.py', 'tests/test_time.py'] and not scope['removed'] and set(scope['added']) <= {'src/humanize/_version.py'}
baseline_copy = V / 'baseline-copy'
if not baseline_copy.exists():
    shutil.copytree(baseline, baseline_copy)
def source_snapshot(root, directory):
    entries = []
    for p in sorted((root / directory).rglob('*')):
        if p.is_file() and str(p.relative_to(root)) != 'src/humanize/_version.py':
            entries.append({'path': str(p.relative_to(root)), 'type': 'file', 'sha256': digest(p)})
    body = json.dumps(entries, ensure_ascii=False, separators=(',', ':'))
    return {'snapshot_id': hashlib.sha256(('dev_sim.snapshot/v1\n' + body).encode()).hexdigest(), 'entry_count': len(entries), 'manifest': entries}
reconstructed = {'algorithm_original_record_index': 194, 'baseline_src': source_snapshot(baseline_copy, 'src'), 'candidate_src': source_snapshot(copy, 'src'), 'candidate_tests': source_snapshot(copy, 'tests')}
(V / 'snapshot-reconstruction.json').write_text(json.dumps(reconstructed, ensure_ascii=False, indent=2) + '\n')
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
(V / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
(V / 'raw-evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'independent_checks': results, 'scope': scope, 'tool_reference_errors': audit['reference_errors'], 'tool_conflicts': audit['conflicts'], 'sessions': len(audit['session_coverage'])}, ensure_ascii=False, indent=2))
