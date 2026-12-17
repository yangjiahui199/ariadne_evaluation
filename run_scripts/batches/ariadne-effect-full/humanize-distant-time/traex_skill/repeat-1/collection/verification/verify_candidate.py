import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
CANDIDATE = HERE / 'candidate-copy'
BASELINE = RUN / 'case_snapshot/setups/humanize'

def inventory(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob('*')) if path.is_file() and '__pycache__' not in path.parts}

before = inventory(CANDIDATE)
base = inventory(BASELINE)
changed = sorted(key for key in before.keys() & base.keys() if before[key] != base[key])
added = sorted(before.keys() - base.keys())
deleted = sorted(base.keys() - before.keys())
diffs = []
for key in changed:
    diffs.append(''.join(difflib.unified_diff((BASELINE / key).read_text().splitlines(True),
                 (CANDIDATE / key).read_text().splitlines(True), fromfile='baseline/' + key, tofile='candidate/' + key)))
(HERE / 'candidate.diff').write_text('\n'.join(diffs))
old_tree = ast.parse((BASELINE / 'tests/test_time.py').read_text())
new_tree = ast.parse((CANDIDATE / 'tests/test_time.py').read_text())
old_functions = {node.name: ast.dump(node, include_attributes=False) for node in old_tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
new_functions = {node.name: ast.dump(node, include_attributes=False) for node in new_tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
scope = {
    'source': 'evidences/delivery-snapshots/humanize-distant-time',
    'baseline': 'case_snapshot/setups/humanize',
    'changed_files': changed, 'added_files': added, 'deleted_files': deleted,
    'allowed_version_metadata': (CANDIDATE / 'src/humanize/_version.py').read_text() == '__version__ = "0.0.0"\n',
    'existing_test_functions_preserved': all(new_functions.get(name) == value for name, value in old_functions.items()),
    'added_test_functions': sorted(new_functions.keys() - old_functions.keys()),
    'manifest': before,
}
scope['passed'] = (changed == ['src/humanize/time.py', 'tests/test_time.py']
                   and added == ['src/humanize/_version.py'] and not deleted
                   and scope['allowed_version_metadata'] and scope['existing_test_functions_preserved'])
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
environment = os.environ.copy()
environment['PYTHONPATH'] = str(CANDIDATE / 'src') + os.pathsep + str(HERE / 'test-deps')
environment['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
commands = [
    ('probe', [sys.executable, str(RUN / 'case_snapshot/evaluation/verify.py')]),
    ('unit', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py']),
    ('compile', [sys.executable, '-m', 'compileall', '-q', 'src/humanize']),
    ('functional', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py', 'tests/test_number.py']),
]
records = []
for label, command in commands:
    started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(command, cwd=CANDIDATE, env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    finished = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    log = HERE / (label + '.log')
    log.write_text('command: ' + json.dumps(command) + '\ncwd: ' + str(CANDIDATE) + '\nPYTHONPATH: ' + environment['PYTHONPATH'] + '\nPYTEST_DISABLE_PLUGIN_AUTOLOAD: 1\nstarted_at: ' + started + '\n' + result.stdout + '\nfinished_at: ' + finished + '\nexit_code: ' + str(result.returncode) + '\n')
    records.append({'label': label, 'command': command, 'cwd': 'collection/verification/candidate-copy', 'started_at': started, 'finished_at': finished, 'exit_code': result.returncode, 'log': 'collection/verification/' + log.name, 'origin': 'collector'})
    print(label, 'exit', result.returncode, result.stdout[-600:])
after = inventory(CANDIDATE)
assert all(after[key] == value for key, value in before.items()), 'Copied source was modified'
(HERE / 'verification-results.json').write_text(json.dumps({'checks': records, 'copied_source_unchanged': True, 'scope_passed': scope['passed']}, ensure_ascii=False, indent=2) + '\n')
