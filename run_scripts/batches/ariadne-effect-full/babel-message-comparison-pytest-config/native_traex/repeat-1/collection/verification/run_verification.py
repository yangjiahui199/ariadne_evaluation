import datetime
import json
import os
import pathlib
import subprocess

v = pathlib.Path(__file__).resolve().parent
root = v.parents[1]
env = dict(os.environ, PYTHONPATH='.:{}'.format(v / 'test-deps'), PYTHONDONTWRITEBYTECODE='1')
commands = [
    ('comparison-probe', ['python3', '-B', str(root / 'case_snapshot/evaluation/verify.py')]),
    ('message-regression', ['python3', '-m', 'pytest', '-q', 'tests/messages/test_catalog.py', '-k', 'test_message_']),
    ('local-compile', ['python3', '-m', 'compileall', '-q', 'babel']),
]
results = []
for name, argv in commands:
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=v / 'candidate-copy', env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finish = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    (v / (name + '.log')).write_text(result.stdout)
    results.append({'name': name, 'argv': argv, 'cwd': str(v / 'candidate-copy'), 'environment': {'PYTHONPATH': env['PYTHONPATH'], 'PYTHONDONTWRITEBYTECODE': '1'}, 'started_at': start, 'finished_at': finish, 'exit_code': result.returncode, 'output_path': 'collection/verification/' + name + '.log', 'origin': 'collector'})
    print(name, result.returncode, result.stdout[:1800])
(v / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
