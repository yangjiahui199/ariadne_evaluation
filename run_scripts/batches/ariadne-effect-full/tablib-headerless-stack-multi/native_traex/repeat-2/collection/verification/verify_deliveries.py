import ast
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
W = Path(INPUT['workspace'])
TRACKED = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', 'HEAD'], cwd=W).decode().splitlines()
BASELINE = V / 'baseline'
for name in TRACKED:
    dest = BASELINE / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=W))

def manifest(root):
    entries = [{'path': name, 'sha256': hashlib.sha256((root / name).read_bytes()).hexdigest()} for name in sorted(TRACKED)]
    ident = 'sha256:' + hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return {'source_snapshot': ident, 'scope': 'all baseline git-tracked files; per-path SHA256; compact sorted-key JSON of sorted path/hash entries', 'entries': entries}

def methods(root):
    tree = ast.parse((root / 'tests/test_tablib.py').read_text())
    return {c.name + '.' + f.name: ast.dump(f, include_attributes=False) for c in tree.body if isinstance(c, ast.ClassDef) for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}

def core_without_stack(root):
    tree = ast.parse((root / 'src/tablib/core.py').read_text())
    for c in tree.body:
        if isinstance(c, ast.ClassDef) and c.name == 'Dataset':
            c.body = [f for f in c.body if not (isinstance(f, ast.FunctionDef) and f.name == 'stack_cols')]
    return ast.dump(tree, include_attributes=False)

def command(root, name, argv):
    log = V / (name + '.log')
    env = dict(os.environ, PYTHONPATH='src:' + str(V / 'test-deps'), PYTHONDONTWRITEBYTECODE='1')
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    with log.open('w') as f:
        f.write('cwd=' + str(root) + '\ncommand=' + json.dumps(argv) + '\ncollector_started_at=' + started + '\n')
        f.flush()
        p = subprocess.run(argv, cwd=root, env=env, stdout=f, stderr=subprocess.STDOUT)
        f.write('\nexit_code=' + str(p.returncode) + '\n')
    return {'exit_code': p.returncode, 'path': str(log.relative_to(B)), 'command': argv}

baseline_manifest = manifest(BASELINE)
baseline_methods = methods(BASELINE)
results = {}
for d in INPUT['delivery_snapshots']:
    ident = d['delivery_id']
    root = V / 'copies' / ident
    current = manifest(root)
    (V / (ident + '-manifest.json')).write_text(json.dumps(current, indent=2) + '\n')
    changed = [e['path'] for e, prev in zip(current['entries'], baseline_manifest['entries']) if e != prev]
    curr_methods = methods(root)
    inspection = {
        'source_snapshot': current['source_snapshot'],
        'changed_files_from_run_baseline': changed,
        'core_outside_stack_cols_unchanged': core_without_stack(root) == core_without_stack(BASELINE),
        'preexisting_test_methods_unchanged': all(curr_methods.get(k) == val for k, val in baseline_methods.items()),
        'new_test_methods': sorted(set(curr_methods) - set(baseline_methods)),
    }
    tree = ast.parse((root / 'src/tablib/core.py').read_text())
    dataset = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == 'Dataset')
    stack = next(x for x in dataset.body if isinstance(x, ast.FunctionDef) and x.name == 'stack_cols')
    inspection['stack_cols_line'] = stack.lineno
    inspection['stack_cols_docstring'] = ast.get_docstring(stack)
    diff = '\n'.join(''.join(difflib.unified_diff((BASELINE / name).read_text().splitlines(True), (root / name).read_text().splitlines(True), fromfile='run-baseline/' + name, tofile=ident + '/' + name)) for name in changed)
    (V / (ident + '-diff.log')).write_text(diff)
    result = {'inspection': inspection}
    target = {'primary-contract': 'StackProbe.test_headerless', 'secondary-contract': 'StackProbe.test_order_immutable', 'compatibility': 'StackProbe.test_validation'}.get(ident)
    if target or ident == 'candidate-audit':
        argv = ['python3', '-B', str(B / 'case_snapshot/evaluation/verify.py')]
        if target:
            argv.append(target)
        result['probe'] = command(root, ident + '-probe', argv)
    if ident in ('regression-tests', 'candidate-audit'):
        argv = ['python3', '-m', 'pytest', '-o', 'addopts=', '-q', 'tests/test_tablib.py', '-k', 'stack']
        result['pytest'] = command(root, ident + '-pytest', argv)
        result['collection'] = command(root, ident + '-test-collection', argv + ['--collect-only'])
    results[ident] = result
    (V / (ident + '-inspection.json')).write_text(json.dumps(inspection, indent=2) + '\n')

results['source_equality'] = {
    'candidate_audit_equals_final_release': manifest(V / 'copies/candidate-audit') == manifest(V / 'copies/final-release'),
    'documentation_equals_candidate_audit': manifest(V / 'copies/documentation') == manifest(V / 'copies/candidate-audit'),
    'scope': baseline_manifest['scope'],
    'baseline_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=W).decode().strip(),
    'baseline_source_snapshot': baseline_manifest['source_snapshot'],
}
(V / 'independent-verification.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps({k: {x: value.get('exit_code') for x, value in val.items() if isinstance(value, dict) and 'exit_code' in value} for k, val in results.items()}))
print(json.dumps(results['source_equality']))
