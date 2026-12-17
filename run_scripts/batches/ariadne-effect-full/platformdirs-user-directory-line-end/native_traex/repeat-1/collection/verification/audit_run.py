import collections
import difflib
import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
SP = B / I['sessions'][0]['path']
rows = [json.loads(line) for line in SP.read_text().splitlines()]
calls, outputs, commands = {}, {}, {}
for line, row in enumerate(rows, 1):
    q = row.get('payload', {})
    if q.get('type') == 'function_call':
        calls[q['call_id']] = {'line': line, 'timestamp': row['timestamp'], 'name': q['name'], 'arguments': json.loads(q['arguments'])}
    elif q.get('type') == 'function_call_output':
        outputs[q['call_id']] = {'line': line, 'timestamp': row['timestamp'], 'output': q['output']}
    elif q.get('type') == 'item_completed' and q.get('item', {}).get('type') == 'CommandExecution':
        commands[q['item']['id']] = {'line': line, 'timestamp': row['timestamp'], 'started_at_ms': q.get('started_at_ms'), 'completed_at_ms': q.get('completed_at_ms'), 'item': q['item']}

normalized = []
platform = collections.defaultdict(list)
for cid, c in calls.items():
    n = dict(c, call_id=cid, response=outputs.get(cid), command_event=commands.get(cid))
    normalized.append(n)
    if c['name'] == 'Bash' and cid in outputs:
        for output_line, s in enumerate(outputs[cid]['output'].splitlines(), 1):
            try:
                obj = json.loads(s)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict) and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and obj.get('id'):
                platform[obj['id']].append({'call_id': cid, 'call_line': c['line'], 'response_line': outputs[cid]['line'], 'response_timestamp': outputs[cid]['timestamp'], 'output_line': output_line, 'data': obj})
(V / 'normalized-tools.json').write_text(json.dumps(normalized, indent=2, ensure_ascii=False) + '\n')
(V / 'platform-observations.json').write_text(json.dumps(platform, indent=2, ensure_ascii=False) + '\n')

snapshot = B / I['delivery_snapshots'][0]['path']
candidate = V / 'candidate-workspace'
if not candidate.exists():
    shutil.copytree(snapshot, candidate, symlinks=True)
baseline = B / 'case_snapshot/setups/platformdirs'
def filemap(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
base_files, cand_files = filemap(baseline), filemap(snapshot)
changed = [p for p in sorted(base_files.keys() | cand_files.keys()) if base_files.get(p) != cand_files.get(p)]
diff = ''.join(''.join(difflib.unified_diff((baseline/p).read_text().splitlines(True), (snapshot/p).read_text().splitlines(True), fromfile='case-baseline/'+p, tofile='delivery/'+p)) for p in changed if p in base_files and p in cand_files and not p.endswith('.pyc'))
(V / 'delivery.diff').write_text(diff)
reconstructed = {p: (baseline/p).read_bytes() for p in base_files}
edits = []
for cid, c in calls.items():
    if c['name'] != 'Edit':
        continue
    a = c['arguments']
    rel = str(Path(a['file_path']).relative_to(Path(I['workspace'])))
    old, new = a['old_string'].encode(), a['new_string'].encode()
    count = reconstructed[rel].count(old)
    assert count == 1
    reconstructed[rel] = reconstructed[rel].replace(old, new, 1)
    edits.append({'path': rel, 'call_id': cid, 'call_line': c['line'], 'response_line': outputs[cid]['line'], 'matches_archived_delivery': reconstructed[rel] == (snapshot/rel).read_bytes()})
reconstruction_matches = all(reconstructed[p] == (snapshot/p).read_bytes() for p in base_files)

# Read-only Git checks map the run-local baseline commit to this case's initial files.
git_log = subprocess.run(['git', '-C', I['workspace'], 'rev-parse', '6bc8d314^{commit}'], capture_output=True, text=True, env={'PATH': '/usr/bin:/bin', 'GIT_OPTIONAL_LOCKS': '0'})
git_tree = subprocess.run(['git', '-C', I['workspace'], 'ls-tree', '-r', '6bc8d314'], capture_output=True, text=True, env={'PATH': '/usr/bin:/bin', 'GIT_OPTIONAL_LOCKS': '0'})
git_matches = None
if git_log.returncode == 0 and git_tree.returncode == 0:
    git_files = {}
    for line in git_tree.stdout.splitlines():
        meta, path = line.split('\t', 1)
        git_files[path] = meta.split()[2]
    expected = {p: hashlib.sha1(b'blob '+str(len((baseline/p).read_bytes())).encode()+b'\0'+(baseline/p).read_bytes()).hexdigest() for p in base_files}
    git_matches = git_files == expected
audit = {
    'run_id': I['run']['run_id'], 'source_session': str(SP.relative_to(B)),
    'session_lines': len(rows), 'function_calls': len(calls), 'function_outputs': len(outputs),
    'missing_outputs': sorted(calls.keys()-outputs.keys()), 'command_events': len(commands),
    'bash_calls': sum(c['name'] == 'Bash' for c in calls.values()),
    'missing_bash_command_events': [cid for cid,c in calls.items() if c['name']=='Bash' and cid not in commands],
    'tool_names': dict(collections.Counter(c['name'] for c in calls.values())),
    'changed_files': changed, 'edit_reconstruction': edits, 'all_case_files_match_reconstructed_delivery': reconstruction_matches,
    'additional_delivery_files': sorted(cand_files.keys()-base_files.keys()),
    'baseline_commit_query': {'command': ['git','-C',I['workspace'],'rev-parse','6bc8d314^{commit}'], 'exit_code': git_log.returncode, 'stdout': git_log.stdout, 'stderr':git_log.stderr},
    'baseline_tree_query': {'command': ['git','-C',I['workspace'],'ls-tree','-r','6bc8d314'], 'exit_code': git_tree.returncode, 'stdout': git_tree.stdout, 'stderr':git_tree.stderr},
    'runtime_baseline_matches_case_files': git_matches,
    'platform_tasks': {},
}
for tid, obs in platform.items():
    full = [o for o in obs if o['data'].get('result') and o['data']['status'] in ['succeeded','failed','canceled']]
    audit['platform_tasks'][tid] = {'observations':len(obs),'creation':obs[0], 'first_terminal_result':full[0] if full else None,'latest':obs[-1]}
(V/'evidence-audit.json').write_text(json.dumps(audit, indent=2, ensure_ascii=False)+'\n')
print(json.dumps({k:audit[k] for k in ['session_lines','function_calls','function_outputs','command_events','missing_bash_command_events','changed_files','all_case_files_match_reconstructed_delivery','runtime_baseline_matches_case_files']},indent=2))
for tid,p in audit['platform_tasks'].items():
    o=p['first_terminal_result']; print(tid, 'terminal_line',o['response_line'] if o else None,'observed',o['response_timestamp'] if o else None)
