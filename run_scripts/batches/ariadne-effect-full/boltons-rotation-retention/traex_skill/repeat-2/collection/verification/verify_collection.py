import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

V = Path(__file__).resolve().parent
B = V.parent.parent
C = V / 'candidate-copy'
A = V / 'baseline-copy'
TMP = V / 'tmp'
TMP.mkdir(exist_ok=True)
env = os.environ.copy()
env.update(TMPDIR=str(TMP), PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(C), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
commands = [
    ('probe', [sys.executable, str(V / 'verify.py')]),
    ('unit', [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--basetemp', str(TMP / 'pytest-unit'), 'tests/test_fileutils.py']),
    ('regression', [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--basetemp', str(TMP / 'pytest-regression'), 'tests/test_fileutils.py', 'tests/test_pathutils.py']),
    ('compileall', [sys.executable, '-m', 'compileall', '-q', 'boltons']),
]
results = {}
for name, cmd in commands:
    r = subprocess.run(cmd, cwd=C, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = 'origin: collector\ncwd: ' + str(C) + '\ncommand: ' + json.dumps(cmd) + '\nPYTHONPATH: ' + str(C) + '\nTMPDIR: ' + str(TMP) + '\n\n' + r.stdout + '\nexit_code: ' + str(r.returncode) + '\n'
    (V / (name + '.log')).write_text(log)
    results[name] = {'command': cmd, 'exit_code': r.returncode, 'log': 'collection/verification/' + name + '.log'}
    print(name, r.returncode, r.stdout.strip())

def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}

before = files(A)
after = files(C)
changed = [p for p in sorted(set(before) | set(after)) if before.get(p) != after.get(p)]
diff = ''.join(''.join(difflib.unified_diff(before.get(p, b'').decode().splitlines(True), after.get(p, b'').decode().splitlines(True), fromfile='baseline/' + p, tofile='candidate/' + p)) for p in changed)
(V / 'candidate.diff').write_text(diff)
session = next((B / 'evidences/trae/sessions').rglob('*.jsonl'))
events = [json.loads(line) for line in session.read_text().splitlines()]
replay = dict(before)
calls = {}
replay_failures = []
edits = []
for n, d in enumerate(events, 1):
    p = d.get('payload', {})
    if p.get('type') == 'function_call':
        calls[p['call_id']] = (n, p)
    elif p.get('type') == 'function_call_output':
        n_call, call = calls.get(p['call_id'], (None, {}))
        if call.get('name') == 'Edit' and str(p.get('output', '')).startswith('Successfully edited'):
            args = json.loads(call['arguments'])
            rel = Path(args['file_path']).relative_to(B / 'workspace').as_posix()
            old, new = args['old_string'], args['new_string']
            txt = replay[rel].decode()
            if txt.count(old) != 1:
                replay_failures.append({'line': n_call, 'path': rel, 'matches': txt.count(old)})
            else:
                replay[rel] = txt.replace(old, new, 1).encode()
            edits.append({'path': rel, 'call_line': n_call, 'output_line': n})
replay_mismatches = [p for p in sorted(set(replay) | set(after)) if replay.get(p) != after.get(p)]
tb = ast.parse(before['tests/test_fileutils.py'])
tc = ast.parse(after['tests/test_fileutils.py'])
old_tests = {n.name: n for n in tb.body if isinstance(n, ast.FunctionDef)}
new_tests = {n.name: n for n in tc.body if isinstance(n, ast.FunctionDef)}
added_tests = sorted(set(new_tests) - set(old_tests))
changed_tests = sorted(k for k in old_tests if k in new_tests and ast.dump(old_tests[k]) != ast.dump(new_tests[k]))
scope = {
    'origin': 'collector',
    'baseline': 'case_snapshot/setups/boltons',
    'candidate_archive': 'evidences/delivery-snapshots/boltons-rotation-retention',
    'baseline_file_count': len(before), 'candidate_file_count': len(after),
    'changed_files': changed,
    'scope_passed': changed == ['CHANGELOG.md', 'boltons/fileutils.py', 'tests/test_fileutils.py'],
    'added_tests': added_tests,
    'removed_tests': sorted(set(old_tests) - set(new_tests)),
    'changed_existing_tests': changed_tests,
    'added_tests_all_use_tmp_path': all(any(a.arg == 'tmp_path' for a in new_tests[k].args.args) for k in added_tests),
    'existing_test_changes_review': 'Only full rotation expectations change: .5 must exist and contain shifted-in content; all other existing test ASTs preserved.',
    'successful_run_edits': edits,
    'replay_failures': replay_failures,
    'replayed_candidate_mismatches': replay_mismatches,
    'runtime_snapshot_binding': {
        'snapshot_id': '151de979e06e1c48ee47eea95faa7557809e9742064fa8bbb6f9160d70179995',
        'run_snapshot_command_line': 393, 'run_snapshot_response_line': 397,
        'entry_count': 114,
        'reason': 'Archived 114 file candidate exactly matches case baseline plus all successful runtime edits; no later source/test/docs mutation after snapshot event. Snapshot ID taken from runtime output, not invented or replaced by archive_tree_sha256.',
    },
    'file_manifest': [{'path': p, 'sha256': hashlib.sha256(after[p]).hexdigest()} for p in sorted(after)],
}
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
(V / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
print('scope', scope['scope_passed'], 'replay mismatches', replay_mismatches, 'added tests', added_tests)
