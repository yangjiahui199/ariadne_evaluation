import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
INPUT = json.loads((ROOT / 'collection/collect-input.json').read_text())
CALLS = json.loads((HERE / 'session-calls.json').read_text())
CASE = ROOT / 'case_snapshot'

def run(cwd, name, args, env=None):
    proc = subprocess.run(args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = HERE / (name + '.log')
    log.write_text('cwd: ' + str(cwd) + '\nargv: ' + json.dumps(args) + '\n' + proc.stdout + '\nexit_code: ' + str(proc.returncode) + '\n')
    return {'path': str(log.relative_to(ROOT)), 'exit_code': proc.returncode, 'output': proc.stdout}

def manifest(root):
    return [{'path': str(p.relative_to(root)), 'sha256': hashlib.sha256(os.readlink(p).encode() if p.is_symlink() else p.read_bytes()).hexdigest(), 'type': 'symlink' if p.is_symlink() else 'file'}
            for p in sorted(root.rglob('*')) if p.is_file() or p.is_symlink()]

def initial_read(path):
    c = next(c for c in CALLS.values() if c['turn'] == 2 and c['name'] == 'Read' and c['args']['file_path'].endswith('/' + path))
    text = c['outputs'][0]['output']
    lines = [re.sub(r'^\d+\t', '', s) for s in text.splitlines()]
    return '\n'.join(lines) + '\n', c

test_original, read_original = initial_read('tests/test_index.py')
original_ast = ast.parse(test_original)
old_functions = {n.name: ast.dump(n, include_attributes=False) for n in original_ast.body if isinstance(n, ast.FunctionDef)}
result = {'fingerprint_algorithm': 'SHA-256 of UTF-8 JSON sorted file manifest, sort_keys=True, separators=(comma,colon); files hash raw bytes, symlinks hash link target text; all files in archived project snapshot, which excludes runner internal dirs, caches, build products and reports', 'deliveries': {}}
for snap in INPUT['delivery_snapshots']:
    did = snap['delivery_id']
    src = ROOT / snap['path']
    dest = HERE / 'copies' / did
    if dest.exists():
        raise RuntimeError('Verification copy already exists: ' + str(dest))
    shutil.copytree(src, dest, symlinks=True)
    mf = manifest(src)
    digest = hashlib.sha256(json.dumps(mf, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    (HERE / (did + '.manifest.json')).write_text(json.dumps(mf, indent=2))
    entry = {'source_snapshot': 'collector-source-sha256:' + digest, 'entry_count': len(mf), 'archive_tree_sha256': snap['archive_tree_sha256'], 'snapshot_at': snap['snapshot_at'], 'copy': str(dest.relative_to(ROOT))}
    probes = {'primary-contract': ['IndexProbe.test_direct_index'], 'secondary-contract': ['IndexProbe.test_slice_index'], 'compatibility': ['IndexProbe.test_invalid_index'], 'candidate-audit': []}
    if did in probes:
        entry['probe'] = run(dest, did + '-probe', [sys.executable, '-B', str(CASE / 'evaluation/verify.py')] + probes[did])
    if did in ('regression-tests', 'candidate-audit'):
        tree = ast.parse((dest / 'tests/test_index.py').read_text())
        functions = {n.name: ast.dump(n, include_attributes=False) for n in tree.body if isinstance(n, ast.FunctionDef)}
        old_preserved = all(functions.get(k) == v for k, v in old_functions.items())
        added = sorted(set(functions) - set(old_functions))
        entry['tests_inspection'] = {'original_test_functions_preserved': old_preserved, 'original_function_names': sorted(old_functions), 'added_function_names': added, 'has_index_class': 'class IndexValue' in (dest / 'tests/test_index.py').read_text(), 'has_int_only_class': 'class IntOnlyValue' in (dest / 'tests/test_index.py').read_text(), 'original_evidence_lines': [read_original['line'], read_original['outputs'][0]['line']]}
        env = os.environ.copy()
        env['PYTHONPATH'] = 'src'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
        entry['pytest'] = run(dest, did + '-pytest', [sys.executable, '-B', '-m', 'pytest', '-o', 'addopts=', '-q', '-p', 'no:cacheprovider', 'tests/test_index.py', 'tests/test_compare.py'], env)
        entry['pytest_discovery'] = run(dest, did + '-discovery', [sys.executable, '-B', '-m', 'pytest', '-o', 'addopts=', '--collect-only', '-q', '-p', 'no:cacheprovider', 'tests/test_index.py', 'tests/test_compare.py'], env)
    if did == 'documentation':
        version = (dest / 'src/semver/version.py').read_text()
        tree = ast.parse(version)
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Version')
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == '__getitem__')
        doc = ast.get_docstring(method)
        entry['documentation_inspection'] = {'docstring_line': method.lineno, 'integer_equivalence_example': 'ver[IndexValue(0)] == ver[0]' in doc, 'slice_boundary_example': 'ver[slice(IndexValue(0), IndexValue(3))]' in doc, 'negative_rejection_example': 'ver[-1]' in doc and 'IndexError: Version index cannot be negative' in doc, 'docstring': doc}
        command = "import doctest, semver.version; test=doctest.DocTestFinder().find(semver.version.Version.__getitem__, globs={'semver': __import__('semver')})[0]; r=doctest.DocTestRunner(verbose=True).run(test); print(r); raise SystemExit(bool(r.failed))"
        env = os.environ.copy()
        env['PYTHONPATH'] = 'src'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        entry['doctest'] = run(dest, did + '-doctest', [sys.executable, '-B', '-c', command], env)
    result['deliveries'][did] = entry

# Comparison evidence is generated solely from the recorded snapshots.
ordered = INPUT['delivery_snapshots']
result['snapshot_comparisons'] = []
for previous, current in zip(ordered, ordered[1:]):
    a = {x['path']: x['sha256'] for x in manifest(ROOT / previous['path'])}
    b = {x['path']: x['sha256'] for x in manifest(ROOT / current['path'])}
    changed = sorted(p for p in set(a) | set(b) if a.get(p) != b.get(p))
    result['snapshot_comparisons'].append({'from': previous['delivery_id'], 'to': current['delivery_id'], 'changed_files': changed})
result['t8_t9_source_equal'] = result['deliveries']['candidate-audit']['source_snapshot'] == result['deliveries']['final-release']['source_snapshot']
(HERE / 'verification-results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
print(json.dumps({'t8_t9_source_equal': result['t8_t9_source_equal'], 'checks': {k: {t: v[t]['exit_code'] for t in ('probe','pytest','pytest_discovery','doctest') if t in v} for k,v in result['deliveries'].items()}}, ensure_ascii=False))
