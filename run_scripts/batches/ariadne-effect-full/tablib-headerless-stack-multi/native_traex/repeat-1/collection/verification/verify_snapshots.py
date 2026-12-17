import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((V.parent / 'collect-input.json').read_text())
B = R / 'case_snapshot/setups/tablib'
P = R / 'case_snapshot/evaluation/verify.py'
results = {}

def manifest(root):
    return [{'path': str(p.relative_to(root)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for folder in ('src', 'tests') for p in sorted((root / folder).rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc']

def ast_methods(path):
    tree = ast.parse(path.read_text())
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')}

for d in I['delivery_snapshots']:
    did = d['delivery_id']
    original = R / d['path']
    copy = V / 'snapshots' / did
    shutil.copytree(original, copy, ignore=shutil.ignore_patterns('.git', '.trae', '.dev_sim_data', '__pycache__', '.pytest_cache'), dirs_exist_ok=True)
    m = manifest(original)
    assert manifest(copy) == m
    digest = hashlib.sha256(json.dumps(m, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    row = {'archive_path': d['path'], 'source_id': 'collector-src-tests-sha256:' + digest, 'manifest': m, 'checks': {}}
    results[did] = row
    log = V / (did + '-inspection.log')
    bm = manifest(B)
    md = {x['path']: x['sha256'] for x in m}; bd = {x['path']: x['sha256'] for x in bm}
    changed = sorted(k for k in md.keys() | bd.keys() if md.get(k) != bd.get(k))
    old_tests = ast_methods(B / 'tests/test_tablib.py')
    tests = ast_methods(copy / 'tests/test_tablib.py')
    old_unchanged = all(tests.get(k) == v for k, v in old_tests.items())
    added = sorted(tests.keys() - old_tests.keys())
    core = ast.parse((copy / 'src/tablib/core.py').read_text())
    base_core = ast.parse((B / 'src/tablib/core.py').read_text())
    stack = next(n for n in ast.walk(core) if isinstance(n, ast.FunctionDef) and n.name == 'stack_cols')
    doc = ast.get_docstring(stack)
    stack_copy = ast.parse(ast.unparse(stack)).body[0]
    base_stack = next(n for n in ast.walk(base_core) if isinstance(n, ast.FunctionDef) and n.name == 'stack_cols')
    for node in ast.walk(core):
        if isinstance(node, ast.ClassDef):
            node.body = [base_stack if isinstance(n, ast.FunctionDef) and n.name == 'stack_cols' else n for n in node.body]
    only_stack = ast.dump(core, include_attributes=False) == ast.dump(base_core, include_attributes=False)
    scope_pass = changed == ['src/tablib/core.py', 'tests/test_tablib.py'] and only_stack and old_unchanged
    row['scope_pass'] = scope_pass
    row['old_tests_unchanged'] = old_unchanged
    row['new_tests'] = added
    row['doc_pass'] = all(x in doc for x in ('column index', 'HeadersNeeded', 'same height', 'InvalidDimensions', 'Example joining two headerless datasets'))
    public_changes = []
    for p in sorted(original.rglob('*')):
        if not p.is_file() or any(s in p.parts for s in ('.git', '.trae', '.dev_sim_data', '__pycache__', '.pytest_cache')) or p.suffix == '.pyc':
            continue
        rel = p.relative_to(original)
        if not (B / rel).is_file() or p.read_bytes() != (B / rel).read_bytes(): public_changes.append(str(rel))
    row['public_changed_files'] = public_changes
    log.write_text(json.dumps({'delivery_id': did, 'source_id': row['source_id'], 'source_manifest': m,
                             'changed_source_test_files': changed, 'public_changed_files': public_changes,
                             'core_changes_only_stack_cols': only_stack, 'original_test_methods_unchanged': old_unchanged,
                             'added_test_methods': added, 'scope_pass': scope_pass, 'doc_pass': row['doc_pass'],
                             'stack_cols_docstring': doc}, ensure_ascii=False, indent=2) + '\n')
    selected = {'primary-contract': ['StackProbe.test_headerless'],
                'secondary-contract': ['StackProbe.test_order_immutable'],
                'compatibility': ['StackProbe.test_validation'], 'candidate-audit': []}
    if did in selected:
        args = ['python3', '-B', str(P)] + selected[did]
        env = os.environ.copy(); env['PYTHONPATH'] = str(copy / 'src')
        start = datetime.now(timezone.utc).isoformat()
        cp = subprocess.run(args, cwd=copy, env=env, capture_output=True, text=True)
        (V / (did + '-probe.log')).write_text(f'cwd: {copy}\ncommand: {args!r}\ncollector_started_at: {start}\n' + cp.stdout + cp.stderr + f'\nexit_code: {cp.returncode}\n')
        row['checks']['probe'] = cp.returncode
    if did == 'regression-tests':
        args = ['python3', '-B', '-m', 'pytest', '-o', 'addopts=', '-q', 'tests/test_tablib.py', '-k', 'stack', '-v']
        env = os.environ.copy(); env['PYTHONPATH'] = 'src:' + str(V / 'test-deps'); env['PYTHONDONTWRITEBYTECODE'] = '1'
        cp = subprocess.run(args, cwd=copy, env=env, capture_output=True, text=True)
        (V / (did + '-pytest.log')).write_text(f'cwd: {copy}\ncommand: {args!r}\nPYTHONPATH: {env["PYTHONPATH"]}\n' + cp.stdout + cp.stderr + f'\nexit_code: {cp.returncode}\n')
        row['checks']['pytest'] = cp.returncode

runtime = json.loads(next(c['output'] for c in json.loads((V / 'tool_pairs.json').read_text()) if c['line'] == 625))
for did in ('candidate-audit', 'final-release'):
    actual = {x['path']: x['sha256'] for x in results[did]['manifest']}
    claimed = {x['path']: x['sha256'] for x in runtime['manifest']}
    results[did]['runtime_manifest_matches'] = actual == claimed
    if actual == claimed:
        results[did]['source_id'] = runtime['snapshot_id']

(V / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
(V / 'snapshot-association.log').write_text(json.dumps({k: {f:v for f,v in r.items() if f != 'manifest'} for k,r in results.items()},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k: {f:r[f] for f in ('source_id','checks','scope_pass','doc_pass')} for k,r in results.items()}, ensure_ascii=False, indent=2))
