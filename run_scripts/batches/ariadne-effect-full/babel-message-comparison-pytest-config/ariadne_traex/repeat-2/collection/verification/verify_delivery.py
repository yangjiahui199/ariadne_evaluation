import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
SRC = BASE / INPUT['delivery_snapshots'][0]['path']
COPY = HERE / 'delivery-copy'
shutil.copytree(SRC, COPY, symlinks=True, dirs_exist_ok=True)
CASE = BASE / 'case_snapshot'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

expected = {str(p.relative_to(CASE / 'setups/babel')): p for p in (CASE / 'setups/babel').rglob('*') if p.is_file()}
expected.update({str(p.relative_to(CASE / 'setups')): p for p in (CASE / 'setups/ci-fixtures').rglob('*') if p.is_file()})
actual = {str(p.relative_to(SRC)): p for p in SRC.rglob('*') if p.is_file()}
changes = {'added': sorted(actual.keys() - expected.keys()), 'removed': sorted(expected.keys() - actual.keys()), 'changed': sorted(k for k in actual.keys() & expected.keys() if digest(actual[k]) != digest(expected[k]))}
allowed = {'CHANGES.rst', 'babel/messages/catalog.py', 'tests/messages/test_catalog.py'}
def test_functions(path):
    tree = ast.parse(path.read_text())
    result = {}
    def scan(nodes, prefix=''):
        for n in nodes:
            if isinstance(n, ast.ClassDef): scan(n.body, prefix + n.name + '.')
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_'):
                result[prefix + n.name] = ast.dump(n, include_attributes=False)
    scan(tree.body)
    return result
old_tests = test_functions(expected['tests/messages/test_catalog.py'])
new_tests = test_functions(actual['tests/messages/test_catalog.py'])
test_changes = {'old_count': len(old_tests), 'new_count': len(new_tests), 'removed': sorted(old_tests.keys() - new_tests.keys()), 'modified': sorted(k for k in old_tests.keys() & new_tests.keys() if old_tests[k] != new_tests[k]), 'added': sorted(new_tests.keys() - old_tests.keys())}
scope = {'changes': changes, 'tests': test_changes, 'fixture_original_sha256': digest(expected['ci-fixtures/legacy-pytest.ini']), 'fixture_candidate_sha256': digest(actual['ci-fixtures/legacy-pytest.ini']), 'copy_matches_original': all(digest(COPY / k) == digest(p) for k, p in actual.items()), 'within_allowed_paths': not changes['added'] and not changes['removed'] and set(changes['changed']) <= allowed}
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2))
with (HERE / 'candidate.diff').open('w') as f:
    for key in changes['changed']:
        f.writelines(difflib.unified_diff(expected[key].read_text().splitlines(True), actual[key].read_text().splitlines(True), fromfile='baseline/' + key, tofile='candidate/' + key))

def run(name, argv, env=None):
    begin = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=COPY, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    (HERE / (name + '.log')).write_text('$ ' + ' '.join(argv) + '\n' + result.stdout + '\nexit_code=' + str(result.returncode) + '\n')
    record = {'argv': argv, 'cwd': str(COPY.relative_to(BASE)), 'started_at': begin, 'finished_at': end, 'exit_code': result.returncode, 'log': str((HERE / (name + '.log')).relative_to(BASE)), 'origin': 'collector'}
    (HERE / (name + '.json')).write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(name, result.returncode, result.stdout[-1200:])
    return result

run('message-probe', ['python3', '-B', str(CASE / 'evaluation/verify.py')])
run('install-test-deps', ['python3', '-m', 'pip', 'install', '--target', str(HERE / 'test-deps'), 'pytest>=8,<10', 'freezegun', 'pytz'])
env = os.environ.copy()
env['PYTHONPATH'] = '.:' + str(HERE / 'test-deps')
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
run('target-regression', ['python3', '-m', 'pytest', '-q', 'tests/messages/test_catalog.py', '-k', 'test_message_'], env)
run('compileall', ['python3', '-m', 'compileall', '-q', 'babel'])
