import datetime
import json
import os
import pathlib
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
COPY = HERE / 'candidate-copy'
ENV = dict(os.environ, PYTHONPATH=str(HERE / 'test-deps'), TMPDIR=str(HERE / 'tmp'),
           PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
(HERE / 'tmp').mkdir(exist_ok=True)

def execute(name, argv):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    with (HERE / (name + '.log')).open('w') as f:
        f.write('origin: collector\ncwd: ' + str(COPY) + '\n')
        f.write('PYTHONPATH=' + ENV['PYTHONPATH'] + '\ncommand: ' + json.dumps(argv) + '\n')
        f.flush()
        proc = subprocess.run(argv, cwd=COPY, env=ENV, stdout=f, stderr=subprocess.STDOUT)
        f.write('\nexit_code: ' + str(proc.returncode) + '\n')
    return {'name': name, 'argv': argv, 'cwd': str(COPY.relative_to(RUN)),
            'origin': 'collector', 'started_at': start,
            'finished_at': datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z'),
            'exit_code': proc.returncode, 'log': str((HERE / (name + '.log')).relative_to(RUN))}

results = []
# snapshot is a local read-only hash operation, not a platform task.
for name, paths, excludes in [
    ('source-snapshot', ['boltons', 'pyproject.toml', 'setup.cfg', 'tox.ini'], ['boltons/__pycache__', 'tests/__pycache__']),
    ('test-snapshot', ['tests'], ['tests/__pycache__', 'tests/.pytest_cache']),
]:
    argv = ['dev_sim', 'snapshot', *paths, '--project-root', str(COPY), '--manifest', '--json']
    for e in excludes:
        argv.extend(['--exclude', e])
    results.append(execute(name, argv))
results.append(execute('acceptance-probes', ['python3', str(RUN / 'case_snapshot/evaluation/verify.py')]))
results.append(execute('unit-tests', ['python3', '-m', 'pytest', '-q', 'tests/test_fileutils.py']))
results.append(execute('compileall', ['python3', '-m', 'compileall', '-q', 'boltons']))
results.append(execute('functional-regression', ['python3', '-m', 'pytest', '-q', 'tests/test_fileutils.py', 'tests/test_pathutils.py']))
(HERE / 'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
print(json.dumps([{'name': x['name'], 'exit_code': x['exit_code']} for x in results]))
