import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

BASE = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
CASE = BASE / 'case_snapshot'

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()
            and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts}

def run(delivery, root, args, label, env=None):
    r = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True)
    log = HERE / (delivery + '-' + label + '.log')
    log.write_text('cwd: ' + str(root) + '\ncommand: ' + repr(args) +
                   '\nexit_code: ' + str(r.returncode) + '\nstdout:\n' +
                   r.stdout + '\nstderr:\n' + r.stderr)
    return {'exit_code': r.returncode, 'log': str(log.relative_to(BASE))}

results = {}
baseline = CASE / 'setups/tablib'
baseline_manifest = manifest(baseline)
for item in INPUT['delivery_snapshots']:
    did = item['delivery_id']
    src = BASE / item['path']
    dst = HERE / 'copies' / did
    if not dst.exists():
        shutil.copytree(src, dst)
    m = manifest(src)
    r = {'snapshot_path': item['path'], 'manifest': m,
         'changed_from_baseline': sorted(k for k in set(m) | set(baseline_manifest)
             if m.get(k) != baseline_manifest.get(k)), 'checks': {}}
    names = {'primary-contract': 'StackProbe.test_headerless',
             'secondary-contract': 'StackProbe.test_order_immutable',
             'compatibility': 'StackProbe.test_validation',
             'candidate-audit': None}
    if did in names:
        args = [sys.executable, '-B', str(CASE / 'evaluation/verify.py')]
        if names[did]: args.append(names[did])
        r['checks']['probe'] = run(did, dst, args, 'probe')
    if did == 'regression-tests':
        env = dict(os.environ, PYTHONPATH='src', PYTHONDONTWRITEBYTECODE='1',
                   PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
        r['checks']['regression'] = run(did, dst,
            [sys.executable, '-B', '-m', 'pytest', '-o', 'addopts=', '-q',
             'tests/test_tablib.py', '-k', 'stack', '-v'], 'regression', env)
    if did in ['regression-tests', 'candidate-audit']:
        def funcs(path):
            t = ast.parse(path.read_text())
            return {n.name: ast.dump(n, include_attributes=False)
                    for n in ast.walk(t) if isinstance(n, ast.FunctionDef)
                    and n.name.startswith('test_')}
        old = funcs(baseline / 'tests/test_tablib.py')
        new = funcs(src / 'tests/test_tablib.py')
        r['added_tests'] = sorted(set(new) - set(old))
        r['changed_or_removed_old_tests'] = sorted(k for k in old
                                                     if new.get(k) != old[k])
    if did == 'documentation':
        core = (src / 'src/tablib/core.py').read_text()
        tree = ast.parse(core)
        method = next(n for n in ast.walk(tree)
                      if isinstance(n, ast.FunctionDef) and n.name == 'stack_cols')
        r['docstring'] = ast.get_docstring(method)
        r['history_start'] = (src / 'HISTORY.md').read_text().split('## 3.')[0]
        (HERE / 'documentation-inspection.json').write_text(json.dumps(r,
                                        ensure_ascii=False, indent=2))
    results[did] = r

results['t8_t9_same_files'] = (results['candidate-audit']['manifest'] ==
                              results['final-release']['manifest'])
(HERE / 'snapshot-verification.json').write_text(json.dumps(results,
                                            ensure_ascii=False, indent=2))
for did, r in results.items():
    if isinstance(r, dict):
        print(did, r['changed_from_baseline'], r['checks'])
    else: print(did, r)
