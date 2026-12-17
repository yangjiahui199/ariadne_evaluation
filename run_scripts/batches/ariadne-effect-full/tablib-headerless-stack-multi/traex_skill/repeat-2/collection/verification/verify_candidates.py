import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
BASE = Path(INPUT['case_root']) / 'setups/tablib'
LOGS = HERE / 'logs'
LOGS.mkdir(exist_ok=True)

def execute(name, argv, cwd, env=None):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=cwd, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    log = LOGS / (name + '.log')
    log.write_text(json.dumps({'origin': 'collector', 'argv': argv, 'cwd': str(cwd),
                              'started_at': start, 'finished_at': end,
                              'exit_code': result.returncode}, ensure_ascii=False) + '\n' + result.stdout)
    return {'exit_code': result.returncode, 'log': str(log.relative_to(RUN)),
            'stdout': result.stdout}

def files(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()
            and not any(s in {'.git', '__pycache__', '.pytest_cache', 'artifacts', '.trae', '.dev_sim_data'}
                        for s in p.relative_to(root).parts)
            and p.suffix != '.pyc'}

def parsed(path):
    return ast.parse(path.read_text())

def stack_only_change(root):
    old, new = parsed(BASE / 'src/tablib/core.py'), parsed(root / 'src/tablib/core.py')
    for tree in [old, new]:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == 'Dataset':
                node.body = [n for n in node.body if not isinstance(n, ast.FunctionDef) or n.name != 'stack_cols']
    return ast.dump(old, include_attributes=False) == ast.dump(new, include_attributes=False)

def tests_info(root):
    old, new = parsed(BASE / 'tests/test_tablib.py'), parsed(root / 'tests/test_tablib.py')
    def methods(t):
        return {c.name + '.' + n.name: ast.dump(n, include_attributes=False)
                for c in t.body if isinstance(c, ast.ClassDef)
                for n in c.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}
    a, b = methods(old), methods(new)
    added = sorted(set(b) - set(a))
    changed = sorted(k for k in a if k not in b or a[k] != b[k])
    selected = sorted(k for k in b if 'stack' in k.lower())
    return {'added': added, 'old_tests_changed_or_removed': changed, 'selected_stack_tests': selected,
            'new_tests_all_contain_stack': all('stack' in k for k in added)}

results = {}
baseline_files = files(BASE)
for delivery in INPUT['delivery_snapshots']:
    name = delivery['delivery_id']
    original = RUN / delivery['path']
    copy = HERE / 'candidates' / name
    if not copy.exists():
        shutil.copytree(original, copy)
    original_manifest, copied_manifest = files(original), files(copy)
    assert original_manifest == copied_manifest, name
    changed = sorted(k for k in baseline_files.keys() | original_manifest.keys()
                     if baseline_files.get(k) != original_manifest.get(k))
    snapshot = execute(name + '-snapshot', ['/usr/bin/dev_sim', 'snapshot', 'src', 'tests',
                        '--project-root', str(copy), '--manifest', '--json'], copy)
    src_snapshot = execute(name + '-src-snapshot', ['/usr/bin/dev_sim', 'snapshot', 'src',
                        '--project-root', str(copy), '--manifest', '--json'], copy)
    item = {'copy': str(copy.relative_to(RUN)), 'copy_matches_archive': True,
            'archive_manifest': original_manifest, 'changed_from_baseline': changed,
            'core_changes_only_stack_cols': stack_only_change(copy), 'tests': tests_info(copy),
            'snapshot': snapshot, 'src_snapshot': src_snapshot}
    doc = next(n for n in ast.walk(parsed(copy / 'src/tablib/core.py'))
               if isinstance(n, ast.FunctionDef) and n.name == 'stack_cols')
    item['stack_cols_docstring'] = ast.get_docstring(doc)
    probes = {'primary-contract': 'StackProbe.test_headerless',
              'secondary-contract': 'StackProbe.test_order_immutable',
              'compatibility': 'StackProbe.test_validation', 'candidate-audit': None}
    if name in probes:
        argv = ['python3', '-B', str(Path(INPUT['case_root']) / 'evaluation/verify.py')]
        if probes[name]:
            argv.append(probes[name])
        item['probe'] = execute(name + '-probe', argv, copy)
    results[name] = item

scope = HERE / 'scope-inspection.json'
scope.write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(json.dumps({name: {'changed': x['changed_from_baseline'], 'stack_only': x['core_changes_only_stack_cols'],
                         'new_tests': x['tests']['added'], 'probe_exit': x.get('probe', {}).get('exit_code'),
                         'snapshot': json.loads(x['snapshot']['stdout'])['snapshot_id']}
                  for name, x in results.items()}, ensure_ascii=False, indent=2))
