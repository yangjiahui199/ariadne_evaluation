import ast
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from collect_helpers import ROOT, VERIFY, INPUT, read

def digest_tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()
            and '__pycache__' not in p.parts and p.suffix != '.pyc'}

def run(cmd, cwd, log):
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env.pop('PYTHONPATH', None)
    p = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=120)
    log.write_text('command: ' + ' '.join(cmd) + '\ncwd: ' + str(cwd) +
                   '\n\n' + p.stdout + '\nexit_code: ' + str(p.returncode) + '\n')
    return {'command': cmd, 'exit_code': p.returncode,
            'log': str(log.relative_to(ROOT)), 'output': p.stdout}

results = {}
probe_names = {'primary-contract': 'CacheProbe.test_fifo',
               'secondary-contract': 'CacheProbe.test_fallback',
               'compatibility': 'CacheProbe.test_legacy_cache_api',
               'candidate-audit': None}
baseline = ROOT / 'case_snapshot/setups/jmespath.py'
for s in INPUT['delivery_snapshots']:
    name = s['delivery_id']
    src = ROOT / s['path']
    dst = VERIFY / 'copies' / name
    if dst.exists():
        raise RuntimeError('Acceptance copy already exists: ' + str(dst))
    shutil.copytree(src, dst)
    folder = VERIFY / 'acceptance' / name
    folder.mkdir(parents=True, exist_ok=True)
    tree = digest_tree(src)
    # Each delivery corresponds to review attempt equal to its message order.
    order = {'primary-contract': 2, 'secondary-contract': 3, 'compatibility': 4,
             'regression-tests': 6, 'documentation': 7, 'candidate-audit': 8,
             'final-release': 9}[name]
    manifest_path = ROOT / f'evidences/dev-flow/ci-tests/rule-review/attempts/{order:04}/review-snapshot.json'
    manifest = json.loads(manifest_path.read_text())
    mismatches = [e['path'] for e in manifest['manifest'] if tree.get(e['path']) != e.get('sha256')]
    base_tree = digest_tree(baseline)
    changes = sorted(k for k in set(tree) | set(base_tree) if tree.get(k) != base_tree.get(k))
    item = {'source_archive': s['path'], 'source_tree': tree,
            'runtime_review_manifest': str(manifest_path.relative_to(ROOT)),
            'manifest_mismatches': mismatches, 'changed_from_original': changes,
            'copy_matches_archive': digest_tree(dst) == tree, 'tests': []}
    if name in probe_names:
        cmd = ['python3', '-B', str(ROOT / 'case_snapshot/evaluation/verify.py')]
        if probe_names[name]:
            cmd.append(probe_names[name])
        item['tests'].append(run(cmd, dst, folder / 'probe.log'))
    if name == 'regression-tests':
        cmd = ['python3', '-B', '-m', 'unittest', '-v', 'tests.test_parser', 'tests.test_search']
        item['tests'].append(run(cmd, dst, folder / 'regression.log'))
        old_ast = ast.parse((baseline / 'tests/test_parser.py').read_text())
        new_ast = ast.parse((dst / 'tests/test_parser.py').read_text())
        old_tests = {n.name for n in ast.walk(old_ast) if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}
        new_tests = {n.name for n in ast.walk(new_ast) if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}
        item['new_test_names'] = sorted(new_tests - old_tests)
        item['removed_test_names'] = sorted(old_tests - new_tests)
        item['cache_regression_source'] = (dst / 'tests/test_parser.py').read_text()
    if name == 'documentation':
        item['changelog_excerpt'] = (dst / 'CHANGELOG.rst').read_text().split('1.0.1')[0]
        mod = ast.parse((dst / 'jmespath/parser.py').read_text())
        parser_cls = next(n for n in mod.body if isinstance(n, ast.ClassDef) and n.name == 'Parser')
        item['parse_docstring'] = ast.get_docstring(next(n for n in parser_cls.body if isinstance(n, ast.FunctionDef) and n.name == 'parse'))
    results[name] = item
    (folder / 'inspection.json').write_text(json.dumps(item, ensure_ascii=False, indent=2))
    print(name, 'manifest mismatches:', len(mismatches), 'changed:', changes,
          'probe exits:', [x['exit_code'] for x in item['tests']])
results['source_comparison'] = {'T7_T8_equal': results['documentation']['source_tree'] == results['candidate-audit']['source_tree'],
                                'T8_T9_equal': results['candidate-audit']['source_tree'] == results['final-release']['source_tree']}
(VERIFY / 'acceptance/results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
print('source comparison', results['source_comparison'])
