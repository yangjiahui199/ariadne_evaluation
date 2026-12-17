import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
C = Path(I['case_root'])

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def manifest(root):
    rows = []
    for p in sorted(root.rglob('*')):
        n = p.relative_to(root).as_posix()
        if p.is_symlink():
            rows.append({'path': n, 'kind': 'symlink', 'target': os.readlink(p)})
        elif p.is_file():
            rows.append({'path': n, 'kind': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return {'source_identity': 'collector-source-tree-sha256:' + digest, 'entries': rows}

def diff(a, b):
    a = {e['path']: e for e in a['entries']}
    b = {e['path']: e for e in b['entries']}
    return [n for n in sorted(a.keys() | b.keys()) if a.get(n) != b.get(n)]

def ast_nodes(path):
    return [ast.dump(n, include_attributes=False) for n in ast.parse(path.read_text()).body]

baseline = C / 'setups/python-semver'
bm = manifest(baseline)
previous = bm
inventory = {'method': 'SHA256 of canonical UTF-8 JSON manifest; file bytes and relative symlink targets; all archived source entries, excluding no source files. Collector identities are not runtime snapshot claims.', 'baseline': bm, 'deliveries': {}}
for s in I['delivery_snapshots']:
    name = s['delivery_id']
    root = R / s['path']
    dest = V / 'copies' / name
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        shutil.copytree(root, dest, symlinks=True)
    sm = manifest(root)
    assert manifest(dest) == sm, f'Copy mismatch: {name}'
    changed = diff(bm, sm)
    allowed = all(n in ('src/semver/version.py', 'tests/test_index.py', 'docs/usage/access-parts-through-index.rst') or n.startswith('changelog.d/') for n in changed)
    old_nodes = ast_nodes(baseline / 'tests/test_index.py')
    new_nodes = ast_nodes(root / 'tests/test_index.py')
    old_tests_preserved = all(n in new_nodes for n in old_nodes)
    inventory['deliveries'][name] = {**sm, 'archive_path': s['path'], 'snapshot_at': s['snapshot_at'], 'archive_tree_sha256_from_runner': s['archive_tree_sha256'], 'copy_path': str(dest.relative_to(R)), 'copy_matched_archive': True, 'changes_from_baseline': changed, 'changes_from_previous': diff(previous, sm), 'within_allowed_source_scope': allowed, 'baseline_test_ast_nodes_preserved': old_tests_preserved}
    previous = sm
(V / 'source-inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + '\n')

results = {}
def run(name, label, args, extra_env=None):
    cwd = V / 'copies' / name
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(cwd / 'src'))
    env.pop('PYTEST_ADDOPTS', None)
    if extra_env:
        env.update(extra_env)
    started = utc()
    p = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finished = utc()
    entry = {'delivery_id': name, 'cwd': str(cwd.relative_to(R)), 'command_argv': args, 'PYTHONPATH': env['PYTHONPATH'], 'started_at': started, 'finished_at': finished, 'exit_code': p.returncode, 'output': p.stdout}
    log = V / f'{name}-{label}.log'
    log.write_text('COLLECTOR independent verification\n' + json.dumps({k:v for k,v in entry.items() if k != 'output'}, ensure_ascii=False, indent=2) + '\n\n' + p.stdout)
    entry['log_path'] = str(log.relative_to(R))
    results[name + '/' + label] = entry
    print(name, label, 'exit', p.returncode, p.stdout.strip().splitlines()[-1:] or [''])
    return entry

for name, test in [('primary-contract', 'IndexProbe.test_direct_index'), ('secondary-contract', 'IndexProbe.test_slice_index'), ('compatibility', 'IndexProbe.test_invalid_index'), ('candidate-audit', None)]:
    args = ['python3', '-B', str(C / 'evaluation/verify.py')]
    if test:
        args.append(test)
    run(name, 'probe', args)

run('regression-tests', 'pytest', ['python3', '-B', '-m', 'pytest', '-o', 'addopts=', '-q', 'tests/test_index.py', 'tests/test_compare.py'])
run('regression-tests', 'named-regressions', ['python3', '-B', '-m', 'pytest', '-o', 'addopts=', '-vv', 'tests/test_index.py::test_getitem_regression_custom_index_matches_plain_int', 'tests/test_index.py::test_getitem_regression_custom_slice_matches_plain_int_slice', 'tests/test_index.py::test_getitem_regression_int_only_object_is_rejected'])

doc_script = '''import doctest, semver
from semver import Version
finder = doctest.DocTestFinder()
runner = doctest.DocTestRunner(verbose=True)
for test in finder.find(Version.__getitem__, globs={'semver': semver, 'Version': Version}):
    runner.run(test)
result = runner.summarize()
print(result)
raise SystemExit(bool(result.failed))
'''
run('documentation', 'docstring', ['python3', '-B', '-c', doc_script])
rst_script = '''import doctest, semver
from semver import Version
result = doctest.testfile('docs/usage/access-parts-through-index.rst', module_relative=False, globs={'Version': Version, 'semver': semver}, verbose=True)
print(result)
raise SystemExit(bool(result.failed))
'''
run('candidate-audit', 'rst-examples', ['python3', '-B', '-c', rst_script])
run('candidate-audit', 'slice-counterexample', ['python3', '-B', '-c', '''from semver import Version
class Index:
    def __init__(self, n): self.n = n
    def __index__(self): return self.n
ver = Version.parse('10.3.2-pre.5+build.10')
actual = ver[Index(0):Index(2):2]
ordinary = ver[0:2:2]
print('Documented expression: ver[Index(0):Index(2):2]')
print('Documented output: (10, 2)')
print('Actual custom index output:', repr(actual))
print('Actual ordinary int output:', repr(ordinary))
assert actual == ordinary == 10
'''])

(V / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
