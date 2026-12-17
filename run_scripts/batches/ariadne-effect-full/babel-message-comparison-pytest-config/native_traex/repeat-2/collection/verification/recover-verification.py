import datetime
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess

v = Path(__file__).resolve().parent
b = v.parent.parent
source = Path('/tmp/tmp.fLzGumAzxJ')
target = v / 'test-deps'
records = json.loads((v / 'verification-commands.json').read_text())
now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
start = now()
packages = {d.metadata['Name']: d.version for d in importlib.metadata.distributions(path=[str(source)])}
assert packages['pytest'] == '9.2.0'
assert packages['freezegun'] == '1.5.5'
assert 'pytz' in packages
shutil.copytree(source, target, dirs_exist_ok=True, symlinks=True)
log = {'source': str(source), 'target': str(target), 'packages': packages, 'source_evidence': 'original session lines 241-242 and 273-274; this run created and populated this dependency directory', 'note': 'Copy dependencies read-only into verification directory after collector download timeout; candidate files remain unchanged.'}
(v / 'dependency-copy.log').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
records.append({'name': 'copy-run-test-deps', 'command': 'Copy exact dependency directory recorded in this run to verification/test-deps', 'cwd': 'collection/verification', 'started_at': start, 'finished_at': now(), 'exit_code': 0, 'log': 'collection/verification/dependency-copy.log', 'origin': 'collector'})
env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH='.:' + str(target), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
start = now()
p = subprocess.run(['python3', '-m', 'pytest', '-q', 'tests/messages/test_catalog.py', '-k', 'test_message_'], cwd=v / 'candidate-workspace', env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(v / 'message-regression.log').write_text(p.stdout)
records.append({'name': 'message-regression', 'command': 'PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_', 'test_deps': str(target), 'cwd': 'collection/verification/candidate-workspace', 'started_at': start, 'finished_at': now(), 'exit_code': p.returncode, 'log': 'collection/verification/message-regression.log', 'origin': 'collector'})
(v / 'verification-commands.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
print(p.stdout)
print('exit_code', p.returncode)
