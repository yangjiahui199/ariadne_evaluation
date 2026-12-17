import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
src = R / I['delivery_snapshots'][0]['path']
dst = V / 'candidate-copy'
shutil.copytree(src, dst, dirs_exist_ok=True)
baseline = R / 'case_snapshot/setups/boltons'

def manifest(p):
    return {str(f.relative_to(p)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in p.rglob('*') if f.is_file()}

bm, cm = manifest(baseline), manifest(src)
changes = sorted(k for k in bm.keys() & cm.keys() if bm[k] != cm[k])
raw = json.loads((R / 'evidences/dev-flow/implementations/review_raw.json').read_text())
rm = {e['path']: e['sha256'] for e in raw['manifest']}
base_raw = json.loads((R / 'evidences/dev-flow/worktree/baseline.json').read_text())['raw']
brm = {e['path']: e['sha256'] for e in base_raw['manifest']}
scope = {
    'snapshot_path': I['delivery_snapshots'][0]['path'],
    'runtime_source_snapshot': json.loads((R / 'evidences/dev-flow/implementations/source_raw.json').read_text())['snapshot_id'],
    'runtime_review_snapshot': raw['snapshot_id'],
    'changed_files': changes,
    'added_files': sorted(cm.keys() - bm.keys()),
    'removed_files': sorted(bm.keys() - cm.keys()),
    'archived_candidate_matches_runtime_review_manifest': cm == rm,
    'case_baseline_matches_runtime_baseline_manifest': bm == brm,
}
for name in changes:
    (V / (name.replace('/', '_') + '.diff')).write_text(''.join(difflib.unified_diff(
        (baseline / name).read_text().splitlines(True),
        (src / name).read_text().splitlines(True), fromfile='baseline/' + name, tofile='candidate/' + name)))
bt = ast.parse((baseline / 'tests/test_fileutils.py').read_text())
ct = ast.parse((src / 'tests/test_fileutils.py').read_text())
bn = {n.name for n in bt.body if isinstance(n, ast.FunctionDef)}
cn = {n.name for n in ct.body if isinstance(n, ast.FunctionDef)}
scope['added_test_functions'] = sorted(cn - bn)
scope['removed_test_functions'] = sorted(bn - cn)
scope['new_test_arguments'] = {n.name: [a.arg for a in n.args.args] for n in ct.body
                               if isinstance(n, ast.FunctionDef) and n.name in cn - bn}
def non_rotate(tree):
    tree.body = [n for n in tree.body if not isinstance(n, ast.FunctionDef) or n.name != 'rotate_file']
    return ast.dump(tree)
scope['production_ast_unchanged_outside_rotate_file'] = non_rotate(ast.parse((baseline / 'boltons/fileutils.py').read_text())) == non_rotate(ast.parse((src / 'boltons/fileutils.py').read_text()))
(V / 'scope-inspection.json').write_text(json.dumps(scope, indent=2, ensure_ascii=False) + '\n')
env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(V / 'tmp'), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
(V / 'tmp').mkdir(exist_ok=True)
results = []
commands = [
    ('acceptance-probe', [sys.executable, str(R / 'case_snapshot/evaluation/verify.py')]),
    ('unit-test', [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_fileutils.py']),
    ('compileall', [sys.executable, '-m', 'compileall', '-q', 'boltons']),
    ('functional-regression', [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_fileutils.py', 'tests/test_pathutils.py']),
]
for label, command in commands:
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(command, cwd=dst, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    (V / (label + '.log')).write_text('cwd: ' + str(dst) + '\ncommand: ' + repr(command) + '\norigin: collector\n' + p.stdout + '\nexit_code: ' + str(p.returncode) + '\n')
    results.append(dict(label=label, command=command, cwd=str(dst), started_at=start, finished_at=end, exit_code=p.returncode, origin='collector'))
(V / 'independent-validation.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps(scope, ensure_ascii=False, indent=2))
print(json.dumps(results, ensure_ascii=False, indent=2))
