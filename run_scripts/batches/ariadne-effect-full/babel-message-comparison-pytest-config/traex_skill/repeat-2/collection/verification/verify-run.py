import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
S = R / I['delivery_snapshots'][0]['path']
B = R / 'case_snapshot/setups/babel'
C = V / 'candidate-source'
shutil.copytree(S, C, dirs_exist_ok=True)
report = {'archive_path': str(S.relative_to(R)), 'copy_path': str(C.relative_to(R)), 'files_changed': [], 'files_removed': [], 'files_added': [], 'commands': []}
for p in B.rglob('*'):
    if p.is_file():
        q = S / p.relative_to(B)
        if not q.exists():
            report['files_removed'].append(str(p.relative_to(B)))
        elif p.read_bytes() != q.read_bytes():
            report['files_changed'].append(str(p.relative_to(B)))
for p in S.rglob('*'):
    if p.is_file() and not (B / p.relative_to(S)).exists():
        report['files_added'].append(str(p.relative_to(S)))
report['copy_content_matches_archive'] = all((C / p.relative_to(S)).read_bytes() == p.read_bytes() for p in S.rglob('*') if p.is_file())
fixture = 'ci-fixtures/legacy-pytest.ini'
report['fixture_unchanged'] = (S / fixture).read_bytes() == (R / 'case_snapshot/setups/ci-fixtures/legacy-pytest.ini').read_bytes()
report['fixture_sha256'] = hashlib.sha256((S / fixture).read_bytes()).hexdigest()
report['fixture_content'] = (S / fixture).read_text()
allowed = {'CHANGES.rst', 'babel/messages/catalog.py', 'tests/messages/test_catalog.py'}
report['allowed_scope'] = set(report['files_changed']) <= allowed and not report['files_removed'] and report['files_added'] == [fixture]
old = (B / 'babel/messages/catalog.py').read_text()
new = (S / 'babel/messages/catalog.py').read_text()
report['production_only_six_guards'] = new.count('        if not isinstance(other, Message):\n            return NotImplemented\n') == 6 and new.replace('        if not isinstance(other, Message):\n            return NotImplemented\n', '') == old
bt = ast.parse((B / 'tests/messages/test_catalog.py').read_text())
st = ast.parse((S / 'tests/messages/test_catalog.py').read_text())
oldnodes = [ast.dump(n) for n in bt.body]
newnodes = [ast.dump(n) for n in st.body]
report['old_test_module_nodes_preserved'] = all(n in newnodes for n in oldnodes)
oldnames = {n.name for n in bt.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
report['added_tests'] = [n.name for n in st.body if isinstance(n, ast.FunctionDef) and n.name not in oldnames]
diffs = []
for f in sorted(report['files_changed']):
    diffs.extend(difflib.unified_diff((B / f).read_text().splitlines(True), (S / f).read_text().splitlines(True), fromfile='baseline/' + f, tofile='candidate/' + f))
(V / 'scope.diff').write_text(''.join(diffs))

def run(name, args, env=None, display=None):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    with (V / (name + '.log')).open('w') as f:
        f.write('COLLECTOR independent verification\nCWD: ' + str(C) + '\nCOMMAND: ' + (display or ' '.join(args)) + '\n')
        f.flush()
        p = subprocess.run(args, cwd=C, env=env, stdout=f, stderr=subprocess.STDOUT)
        f.write('\nEXIT_CODE=' + str(p.returncode) + '\n')
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    report['commands'].append({'name': name, 'command': display or ' '.join(args), 'cwd': str(C.relative_to(R)), 'started_at': start, 'finished_at': end, 'exit_code': p.returncode, 'log': str((V / (name + '.log')).relative_to(R))})
    return p.returncode

env = os.environ.copy()
env['PYTHONDONTWRITEBYTECODE'] = '1'
env['PYTHONPATH'] = '.'
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
run('comparison-probe', [sys.executable, '-B', str(R / 'case_snapshot/evaluation/verify.py')], env)
deps = V / 'test-deps'
run('install-test-deps', [sys.executable, '-m', 'pip', 'install', '--target', str(deps), 'pytest>=8,<10', 'freezegun~=1.0'], env)
env['PYTHONPATH'] = '.:' + str(deps)
run('message-regression', [sys.executable, '-m', 'pytest', '-q', 'tests/messages/test_catalog.py', '-k', 'test_message_'], env, 'PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_')
run('compileall', [sys.executable, '-m', 'compileall', '-q', 'babel'], env, 'python3 -m compileall -q babel')
(V / 'verification-results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
