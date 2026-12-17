import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

here = Path(__file__).resolve().parent
run = here.parent.parent
inp = json.loads((run / 'collection/collect-input.json').read_text())
baseline = run / 'case_snapshot/setups/tablib'
probe = run / 'case_snapshot/evaluation/verify.py'

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()
            and not any(x in p.relative_to(root).parts for x in
                        ['__pycache__', '.pytest_cache', '.git', 'artifacts', 'coverage', '.dev_sim_data'])}

def digest(m):
    return hashlib.sha256(json.dumps(m, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

results = {}
base = manifest(baseline)
previous = base
names = {'primary-contract': 'StackProbe.test_headerless',
         'secondary-contract': 'StackProbe.test_order_immutable',
         'compatibility': 'StackProbe.test_validation', 'candidate-audit': None}
for item in inp['delivery_snapshots']:
    did = item['delivery_id']
    src = run / item['path']
    dst = here / 'copies' / did
    if not dst.exists():
        shutil.copytree(src, dst)
    m = manifest(src)
    assert manifest(dst) == m
    rec = {'snapshot_path': item['path'], 'snapshot_at': item['snapshot_at'],
           'source_snapshot': 'collected-source-sha256:' + digest(m),
           'manifest': m, 'copy_manifest_verified': True,
           'changed_from_baseline': [p for p in sorted(set(m) | set(base)) if m.get(p) != base.get(p)],
           'changed_from_previous_delivery': [p for p in sorted(set(m) | set(previous)) if m.get(p) != previous.get(p)]}
    outdir = here / 'checks' / did
    outdir.mkdir(parents=True, exist_ok=True)
    for rel in rec['changed_from_baseline']:
        if rel.endswith(('.py', '.md', '.rst')) and (baseline/rel).exists() and (src/rel).exists():
            diff = ''.join(difflib.unified_diff((baseline/rel).read_text().splitlines(True),
                                              (src/rel).read_text().splitlines(True),
                                              fromfile='baseline/'+rel, tofile=did+'/'+rel))
            (outdir / (rel.replace('/', '_') + '.diff')).write_text(diff)
    tree = ast.parse((src/'src/tablib/core.py').read_text())
    ds = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Dataset')
    fn = next(n for n in ds.body if isinstance(n, ast.FunctionDef) and n.name == 'stack_cols')
    rec['stack_cols_docstring'] = ast.get_docstring(fn)
    rec['stack_cols_line'] = fn.lineno
    tests_tree = ast.parse((src/'tests/test_tablib.py').read_text())
    rec['stack_test_names'] = [n.name for n in ast.walk(tests_tree)
                             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                             and n.name.startswith('test') and 'stack' in n.name]
    if did in names:
        command = ['python3', '-B', str(probe)]
        if names[did]:
            command.append(names[did])
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(dst/'src'))
        proc = subprocess.run(command, cwd=dst, env=env, capture_output=True, text=True)
        (outdir/'probe.log').write_text('COMMAND: '+repr(command)+'\nCWD: '+str(dst)+
                                      '\nEXIT_CODE: '+str(proc.returncode)+'\nSTDOUT:\n'+
                                      proc.stdout+'\nSTDERR:\n'+proc.stderr)
        rec['probe_exit_code'] = proc.returncode
        rec['probe_log'] = str((outdir/'probe.log').relative_to(run))
    (outdir/'inspection.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    results[did] = rec
    previous = m
(here/'snapshot-inspections.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(json.dumps({k: {f:v for f,v in r.items() if f in ['source_snapshot','changed_from_baseline',
      'changed_from_previous_delivery','stack_test_names','probe_exit_code']} for k,r in results.items()},
      ensure_ascii=False, indent=2))
