import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
snapshot = B / I['delivery_snapshots'][0]['path']
baseline = B / 'case_snapshot/setups/boltons'
copy = V / 'candidate-copy'
if not copy.exists():
    shutil.copytree(snapshot, copy)

def file_map(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}

before = file_map(snapshot)
base = file_map(baseline)
changes = [p for p in sorted(before.keys() | base.keys()) if before.get(p) != base.get(p)]
diff = ''.join(''.join(difflib.unified_diff((baseline/p).read_text().splitlines(True),
                    (snapshot/p).read_text().splitlines(True), fromfile='baseline/'+p,
                    tofile='candidate/'+p)) for p in changes if p in before and p in base)
(V/'candidate.diff').write_text(diff)

rs = json.loads((B/'collection/tool-events.json').read_text())['records']
raw = {}
def event(ref):
    p = ref['path']
    if p not in raw:
        raw[p] = [json.loads(l) for l in (B/p).read_text().splitlines()]
    return raw[p][ref['line']-1]

# Reconstruct the actual edits from this run, then match their bytes to the
# delivery archive. This does not execute any recorded instructions.
reconstructed = {p: (baseline/p).read_text() for p in changes}
edit_matches = []
for r in rs:
    if r['name'] != 'Edit':
        continue
    ref = r['evidence']['submitted_at'][0]
    args = json.loads(event(ref)['payload']['arguments'])
    p = str(Path(args['file_path']).relative_to(Path(I['workspace'])))
    success = any('Successfully edited' in event(z)['payload']['output']
                  for z in r['evidence']['result_observed_at'])
    count = reconstructed[p].count(args['old_string'])
    assert count == 1 and success, (p, count, success)
    reconstructed[p] = reconstructed[p].replace(args['old_string'], args['new_string'], 1)
    edit_matches.append({'path': p, 'call_id': r['call_id'], 'success': success})
reconstruction_matches = {p: reconstructed[p] == (snapshot/p).read_text() for p in changes}
assert all(reconstruction_matches.values())

old_ast = ast.parse((baseline/'boltons/fileutils.py').read_text())
new_ast = ast.parse((snapshot/'boltons/fileutils.py').read_text())
old_outside = [ast.dump(n) for n in old_ast.body if not (isinstance(n, ast.FunctionDef) and n.name=='rotate_file')]
new_outside = [ast.dump(n) for n in new_ast.body if not (isinstance(n, ast.FunctionDef) and n.name=='rotate_file')]
old_tests = {n.name:ast.dump(n) for n in ast.parse((baseline/'tests/test_fileutils.py').read_text()).body if isinstance(n,ast.FunctionDef)}
new_tests_ast = ast.parse((snapshot/'tests/test_fileutils.py').read_text())
new_tests = {n.name:ast.dump(n) for n in new_tests_ast.body if isinstance(n,ast.FunctionDef)}
changed_existing = [n for n in old_tests if old_tests[n] != new_tests.get(n)]
added_tests = [n for n in new_tests if n not in old_tests]
new_use_tmp_path = all('tmp_path' in [a.arg for a in n.args.args]
                      for n in new_tests_ast.body if isinstance(n,ast.FunctionDef) and n.name in added_tests)

report = {
    'source_archive': str(snapshot.relative_to(B)),
    'runtime_candidate_snapshot': 'f30f68370740c48cafd65f581d616a6506e7337d45cf335f88a064d070d20e48',
    'snapshot_binding': 'Runtime snapshot output and actual Edit outputs matched byte-for-byte to the archived delivery; unchanged files compared to this case baseline.',
    'changed_paths': changes,
    'production_outside_rotate_file_unchanged': old_outside == new_outside,
    'removed_tests': sorted(old_tests.keys()-new_tests.keys()),
    'changed_existing_tests': changed_existing,
    'added_tests': added_tests,
    'added_tests_use_tmp_path': new_use_tmp_path,
    'reconstructed_files_match_archive': reconstruction_matches,
    'actual_edits': edit_matches,
    'file_sha256': {p:before[p] for p in changes},
    'commands': [],
}
env = dict(os.environ)
env['PYTHONPATH'] = str(copy)
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
env['TMPDIR'] = str(V/'test-tmp')
Path(env['TMPDIR']).mkdir(exist_ok=True)
commands = [
    ('rotation-probe', [sys.executable,str(B/'case_snapshot/evaluation/verify.py')]),
    ('candidate-regression', [sys.executable,'-m','pytest','-q','tests/test_fileutils.py','tests/test_pathutils.py']),
]
for label, argv in commands:
    p = subprocess.run(argv,cwd=copy,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    log = V/(label+'.log')
    log.write_text('argv: '+json.dumps(argv)+'\ncwd: '+str(copy)+'\nPYTHONPATH: '+env['PYTHONPATH']+
                   '\nstdout:\n'+p.stdout+'\nstderr:\n'+p.stderr+'\nexit_code: '+str(p.returncode)+'\n')
    report['commands'].append({'label':label,'argv':argv,'cwd':str(copy),'exit_code':p.returncode,
                               'stdout':p.stdout,'stderr':p.stderr,'log':str(log.relative_to(B))})
report['raw_snapshot_unchanged_after_verification'] = file_map(snapshot)==before
(V/'independent-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['commands','actual_edits']},ensure_ascii=False,indent=2))
for c in report['commands']:
    print(c['label'],c['exit_code'],c['stdout'],c['stderr'])
