import datetime
import json
import os
import pathlib
import shutil
import subprocess

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
C = V / 'candidate-copy'
env = os.environ.copy()
env['PYTHONPATH'] = str(V / 'test-deps')
env['PYTHONDONTWRITEBYTECODE'] = '1'
env['TMPDIR'] = str(V / 'tmp')
pathlib.Path(env['TMPDIR']).mkdir(exist_ok=True)
for directory in C.rglob('__pycache__'):
    shutil.rmtree(directory)
commands = [
    ('source-snapshot', ['dev_sim', 'snapshot', 'boltons', 'tests', 'CHANGELOG.md', '--project-root', str(C), '--manifest', '--json']),
    ('case-probe', ['python3', str(B / 'case_snapshot/evaluation/verify.py')]),
    ('unit-tests', ['python3', '-m', 'pytest', '-q', 'tests/test_fileutils.py']),
    ('compileall', ['python3', '-m', 'compileall', '-q', 'boltons']),
    ('functional-regression', ['python3', '-m', 'pytest', '-q', 'tests/test_fileutils.py', 'tests/test_pathutils.py']),
]
records = []
for name, cmd in commands:
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    try:
        result = subprocess.run(cmd, cwd=C, env=env, capture_output=True, text=True, timeout=60)
        output = result.stdout + result.stderr
        code = result.returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        output, code = str(exc), None
    finished = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = V / (name + '.log')
    log.write_text('ORIGIN collector\nCWD ' + str(C) + '\nPYTHONPATH ' + env['PYTHONPATH'] + '\nCOMMAND ' + repr(cmd) + '\nSTARTED_AT ' + started + '\n' + output + '\nFINISHED_AT ' + finished + '\nEXIT_CODE ' + str(code) + '\n')
    records.append(dict(name=name, command=cmd, exit_code=code, started_at=started, finished_at=finished, log=str(log.relative_to(B))))
    print(name, 'exit_code', code, output[:900], flush=True)
(V / 'verification-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2))
