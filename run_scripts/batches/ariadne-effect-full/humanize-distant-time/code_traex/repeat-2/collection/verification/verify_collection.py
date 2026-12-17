import datetime as dt
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SNAP = RUN / INPUT['delivery_snapshots'][0]['path']
COPY = HERE / 'candidate-copy'
shutil.copytree(SNAP, COPY, dirs_exist_ok=True)
BASE = RUN / 'case_snapshot/setups/humanize'
def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}
a, b = manifest(BASE), manifest(SNAP)
source = json.loads((RUN / 'evidences/dev-flow/implementations/source.json').read_text())
recorded = source['raw']['review']['manifest']
report = {
    'source_snapshot': source['source_snapshot'],
    'test_snapshot': source['test_snapshot'],
    'review_snapshot': source['review_snapshot'],
    'manifest_mismatches': [x['path'] for x in recorded if b.get(x['path']) != x['sha256']],
    'extra_to_runtime_manifest': sorted(b.keys() - {x['path'] for x in recorded}),
    'added_to_baseline': sorted(b.keys() - a.keys()),
    'removed_from_baseline': sorted(a.keys() - b.keys()),
    'changed_from_baseline': [p for p in sorted(a.keys() & b.keys()) if a[p] != b[p]],
    'metadata_content': (SNAP / 'src/humanize/_version.py').read_text(),
    'metadata_ignored': '_version.py' in (BASE / '.gitignore').read_text(),
}
(HERE / 'snapshot-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
(HERE / 'candidate.diff').write_text(''.join(
    ''.join(difflib.unified_diff((BASE / name).read_text().splitlines(True),
                               (SNAP / name).read_text().splitlines(True),
                               fromfile='baseline/' + name, tofile='candidate/' + name))
    for name in report['changed_from_baseline']))
events = []
def execute(name, argv, cwd=COPY, env=None):
    started = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    with (HERE / (name + '.log')).open('w') as out:
        out.write('COMMAND: ' + json.dumps(argv) + '\nCWD: ' + str(cwd) + '\n')
        out.flush()
        process = subprocess.run(argv, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, env=env)
        out.write('\nEXIT_CODE: ' + str(process.returncode) + '\n')
    events.append({'name': name, 'command': argv, 'cwd': str(cwd), 'started_at': started,
                   'finished_at': dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z'),
                   'exit_code': process.returncode, 'log': str((HERE / (name + '.log')).relative_to(RUN))})
    (HERE / 'verification-commands.json').write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n')
    print(name, process.returncode, flush=True)
    return process.returncode
execute('case-probe', [sys.executable, str(RUN / 'case_snapshot/evaluation/verify.py')])
deps = HERE / 'test-deps'
execute('test-deps-install', [sys.executable, '-m', 'pip', 'install', '--target', str(deps), 'pytest>=9,<10', 'freezegun'], cwd=HERE)
env = dict(os.environ, PYTHONPATH=str(COPY / 'src') + ':' + str(deps), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
execute('import-check', [sys.executable, '-c', 'import humanize, pytest, freezegun; print(humanize.__file__); print(pytest.__version__); print(freezegun.__version__)'], env=env)
execute('local-unit-test', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py'], env=env)
execute('local-compile', [sys.executable, '-m', 'compileall', '-q', 'src/humanize'], env=env)
execute('local-functional-test', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py', 'tests/test_number.py'], env=env)
