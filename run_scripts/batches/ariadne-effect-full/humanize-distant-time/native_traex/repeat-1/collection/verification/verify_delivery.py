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
ARCHIVE = RUN / INPUT['delivery_snapshots'][0]['path']
BASE = RUN / 'case_snapshot/setups/humanize'
COPY = HERE / 'candidate-copy'
shutil.copytree(ARCHIVE, COPY)

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

original = manifest(ARCHIVE)
copied = manifest(COPY)
baseline = manifest(BASE)
changed = sorted(p for p in original.keys() | baseline.keys()
                 if original.get(p) != baseline.get(p))
source_changed = [p for p in changed if p != 'src/humanize/_version.py']
version_content = (ARCHIVE/'src/humanize/_version.py').read_text()
assert version_content == '__version__ = "0.0.0"\n'
report = {'archive_path': str(ARCHIVE.relative_to(RUN)),
          'archive_tree_sha256_from_runner': INPUT['delivery_snapshots'][0]['archive_tree_sha256'],
          'copy_identical_before_verification': copied == original,
          'changed_paths': changed,
          'source_changed_paths': source_changed,
          'allowed_paths_only': source_changed == ['src/humanize/time.py', 'tests/test_time.py'],
          'permitted_local_generated_metadata': {
              'path':'src/humanize/_version.py', 'content':version_content,
              'excluded_from_runtime_source_snapshot':True,
              'evidence':'session lines 62, 186, 319, 323, 326, 328'},
          'archive_manifest': original}
(HERE / 'snapshot-inspection.json').write_text(json.dumps(report, indent=2) + '\n')
with (HERE / 'source-and-tests.diff').open('w') as f:
    for p in changed:
        if p in baseline and p in original:
            f.writelines(difflib.unified_diff((BASE/p).read_text().splitlines(True),
                                            (ARCHIVE/p).read_text().splitlines(True),
                                            fromfile='baseline/'+p, tofile='delivery/'+p))

records = []
def execute(label, argv, env=None):
    result = subprocess.run(argv, cwd=COPY, env=env, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    (HERE / (label + '.log')).write_text(result.stdout)
    records.append({'label': label, 'command': argv, 'cwd': str(COPY.relative_to(RUN)),
                    'exit_code': result.returncode, 'log': str((HERE/(label+'.log')).relative_to(RUN))})
    (HERE / 'verification-commands.json').write_text(json.dumps(records, indent=2) + '\n')
    print(label, 'exit_code=', result.returncode, result.stdout[-800:], flush=True)
    return result.returncode

execute('requirement-probe', [sys.executable, str(RUN/'case_snapshot/evaluation/verify.py')])
DEPS = HERE / 'test-deps'
if execute('install-test-deps', [sys.executable, '-m', 'pip', 'install', '--target', str(DEPS),
                               'pytest>=9,<10', 'freezegun']) != 0:
    raise SystemExit('Independent test dependency preparation failed; see log')
(COPY/'src/humanize/_version.py').write_text('__version__ = "0.0.0"\n')
env = dict(os.environ, PYTHONPATH=str(COPY/'src')+os.pathsep+str(DEPS), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
execute('unit-tests', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py'], env)
execute('compileall', [sys.executable, '-m', 'compileall', '-q', 'src/humanize'], env)
execute('functional-regression', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py', 'tests/test_number.py'], env)
assert manifest(ARCHIVE) == original, 'Original archive changed'
