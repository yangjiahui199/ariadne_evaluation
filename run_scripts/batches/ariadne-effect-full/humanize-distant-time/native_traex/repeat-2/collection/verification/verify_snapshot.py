import datetime as dt
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

V = Path(__file__).resolve().parent
B = V.parent.parent
original = B / 'evidences/delivery-snapshots/humanize-distant-time'
baseline = B / 'case_snapshot/setups/humanize'
candidate = V / 'candidate-copy'

def file_map(root):
    return {str(p.relative_to(root)): p for p in root.rglob('*') if p.is_file()}

def hashes(root):
    return {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in file_map(root).items()}

before = hashes(original)
shutil.copytree(original, candidate)
assert hashes(candidate) == before
base_files, cand_files = file_map(baseline), file_map(candidate)
changed = [k for k in sorted(base_files.keys() | cand_files.keys())
           if k not in base_files or k not in cand_files
           or base_files[k].read_bytes() != cand_files[k].read_bytes()]
diff = ''.join(''.join(difflib.unified_diff(
    base_files[k].read_text().splitlines(True), cand_files[k].read_text().splitlines(True),
    fromfile='baseline/' + k, tofile='candidate/' + k))
    for k in changed if k in base_files and k in cand_files)
(V / 'scope.diff').write_text(diff, encoding='utf-8')
scope = {
    'original': str(original.relative_to(B)),
    'copy': str(candidate.relative_to(B)),
    'copy_matches_original_before_tests': True,
    'all_byte_changes': changed,
    'ignored_generated_metadata': {
        'path': 'src/humanize/_version.py',
        'contents': cand_files['src/humanize/_version.py'].read_text(),
        'ignore_rule_present_and_unchanged':
            'src/*/_version.py' in base_files['.gitignore'].read_text()
            and base_files['.gitignore'].read_bytes() == cand_files['.gitignore'].read_bytes(),
    },
    'source_changes': [k for k in changed if k != 'src/humanize/_version.py'],
    'original_sha256_by_file': before,
    'baseline_sha256_by_file': hashes(baseline),
}
(V / 'scope.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')

records = []
def execute(name, argv, env=None, cwd=candidate):
    start = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    end = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    (V / (name + '.log')).write_text(
        'Command: ' + json.dumps(argv) + '\nCWD: ' + str(cwd) + '\n'
        + result.stdout + '\nExit code: ' + str(result.returncode) + '\n')
    records.append({'name': name, 'argv': argv, 'cwd': str(cwd.relative_to(B)),
                    'started_at': start, 'finished_at': end, 'exit_code': result.returncode,
                    'log': str((V / (name + '.log')).relative_to(B))})
    print(name, 'exit_code=', result.returncode, flush=True)
    return result.returncode

execute('case-probe', [sys.executable, str(B / 'case_snapshot/evaluation/verify.py')])
deps = V / 'deps'
code = execute('prepare-test-deps', [sys.executable, '-m', 'pip', 'install', '--target',
               str(deps), 'pytest>=9,<10', 'freezegun'])
if code == 0:
    env = dict(os.environ, PYTHONPATH=str(candidate / 'src') + ':' + str(deps),
               PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PY_COLORS='0')
    execute('unit-tests', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py'], env)
    execute('compileall', [sys.executable, '-m', 'compileall', '-q', 'src/humanize'], env)
    execute('functional-tests', [sys.executable, '-m', 'pytest', '-q',
                               'tests/test_time.py', 'tests/test_number.py'], env)
assert hashes(original) == before
scope['original_unchanged_after_tests'] = True
scope['tested_original_files_unchanged_in_copy'] = all(
    (candidate / k).is_file() and hashlib.sha256((candidate / k).read_bytes()).hexdigest() == h
    for k, h in before.items())
(V / 'scope.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
(V / 'verification-runs.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
