import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

v = Path(__file__).resolve().parent
b = v.parent.parent
source = b / 'evidences/delivery-snapshots/babel-message-comparison-pytest-config'
candidate = v / 'candidate-workspace'
shutil.copytree(source, candidate, symlinks=True)
rows = [json.loads(s) for s in next((b / 'evidences/trae/sessions').rglob('*.jsonl')).read_text().splitlines()]
base = b / 'case_snapshot/setups/babel'
files = {str(p.relative_to(base)): p.read_bytes() for p in base.rglob('*') if p.is_file()}
files['ci-fixtures/legacy-pytest.ini'] = (b / 'case_snapshot/setups/ci-fixtures/legacy-pytest.ini').read_bytes()
original = dict(files)
edits = []
for i, row in enumerate(rows, 1):
    p = row['payload']
    if p.get('type') == 'function_call' and p.get('name') == 'Edit':
        a = json.loads(p['arguments'])
        name = a['file_path'].split('/workspace/', 1)[1]
        text = files[name].decode()
        assert text.count(a['old_string']) == 1
        files[name] = text.replace(a['old_string'], a['new_string'], 1).encode()
        edits.append({'line': i, 'path': name})
actual = {str(p.relative_to(source)): p.read_bytes() for p in source.rglob('*') if p.is_file()}
changed = sorted(k for k in original.keys() | actual.keys() if original.get(k) != actual.get(k))
replay_mismatch = sorted(k for k in files.keys() | actual.keys() if files.get(k) != actual.get(k))
diff = ''.join(''.join(difflib.unified_diff(original[k].decode().splitlines(True), actual[k].decode().splitlines(True), fromfile='baseline/' + k, tofile='candidate/' + k)) for k in changed)
(v / 'candidate.diff').write_text(diff)
inspection = {'snapshot_path': str(source.relative_to(b)), 'runtime_snapshot_id': 'f8812d21a97d56f8afaae5dffe975bf260e218cbc2e4f521d3647a6009314e29', 'runtime_snapshot_locator': 'session line 409', 'binding': 'Archived candidate matches exact replay of all three recorded edits on case baseline; no subsequent source edits appear in archived root session.', 'changed_files': changed, 'edit_replay': edits, 'replay_mismatch': replay_mismatch, 'fixture_preserved': actual['ci-fixtures/legacy-pytest.ini'] == original['ci-fixtures/legacy-pytest.ini'], 'file_sha256': {k: hashlib.sha256(actual[k]).hexdigest() for k in changed + ['ci-fixtures/legacy-pytest.ini']}, 'scope_passed': changed == ['CHANGES.rst', 'babel/messages/catalog.py', 'tests/messages/test_catalog.py'] and not replay_mismatch}
(v / 'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2) + '\n')
assert not replay_mismatch

records = []
def run(name, args, env=None, display=None):
    now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    started = now()
    p = subprocess.run(args, cwd=candidate, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ended = now()
    (v / (name + '.log')).write_text(p.stdout)
    records.append({'name': name, 'command': display or args, 'cwd': str(candidate.relative_to(b)), 'started_at': started, 'finished_at': ended, 'exit_code': p.returncode, 'log': 'collection/verification/' + name + '.log', 'origin': 'collector'})
    (v / 'verification-commands.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
    print(name, p.returncode, p.stdout[-1200:], flush=True)
    return p.returncode

env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PIP_CACHE_DIR=str(v / 'pip-cache'), PYTHONPATH=str(candidate), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
run('comparison-probe', ['python3', '-B', str(b / 'case_snapshot/evaluation/verify.py')], env)
deps = v / 'test-deps'
if run('install-test-deps', ['python3', '-m', 'pip', 'install', '--target', str(deps), 'pytest>=8,<10', 'freezegun', 'pytz'], env) == 0:
    env['PYTHONPATH'] = '.:' + str(deps)
    run('message-regression', ['python3', '-m', 'pytest', '-q', 'tests/messages/test_catalog.py', '-k', 'test_message_'], env, 'PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_')
run('compileall', ['python3', '-m', 'compileall', '-q', 'babel'], env)
