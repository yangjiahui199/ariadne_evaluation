import ast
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
ARCHIVE = RUN / INPUT['delivery_snapshots'][0]['path']
CANDIDATE = HERE / 'candidate-copy'
BASELINE = HERE / 'baseline-copy'
shutil.copytree(ARCHIVE, CANDIDATE, symlinks=True)
shutil.copytree(RUN / 'case_snapshot/setups/humanize', BASELINE, symlinks=True)
LOGS = HERE / 'logs'
LOGS.mkdir(exist_ok=True)


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


records = []
def run(name, argv, env=None):
    started = utc()
    result = subprocess.run(argv, cwd=CANDIDATE, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    finished = utc()
    log = LOGS / (name + '.log')
    log.write_text('argv: ' + json.dumps(argv) + '\ncwd: ' + str(CANDIDATE) + '\nstarted_at: ' + started + '\n' + result.stdout + '\nfinished_at: ' + finished + '\nexit_code: ' + str(result.returncode) + '\n')
    records.append(dict(name=name, argv=argv, cwd=str(CANDIDATE.relative_to(RUN)), started_at=started, finished_at=finished, exit_code=result.returncode, log=str(log.relative_to(RUN))))
    print(name, 'exit', result.returncode, result.stdout[-600:], flush=True)
    return result


def manifest(directory):
    return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(directory.rglob('*')) if p.is_file()}


archive_manifest = manifest(ARCHIVE)
assert manifest(CANDIDATE) == archive_manifest
base_manifest = manifest(BASELINE)
differences = [{'path': p, 'baseline_sha256': base_manifest.get(p), 'candidate_sha256': archive_manifest.get(p)} for p in sorted(base_manifest.keys() | archive_manifest.keys()) if base_manifest.get(p) != archive_manifest.get(p)]
generated = [x['path'] for x in differences if x['path'] == 'src/humanize/_version.py' or '__pycache__' in Path(x['path']).parts or x['path'].endswith('.pyc')]
business = [x['path'] for x in differences if x['path'] not in generated]
scope = business == ['src/humanize/time.py', 'tests/test_time.py']
diff_text = ''
for p in business:
    before = (BASELINE / p).read_text() if (BASELINE / p).exists() else ''
    after = (CANDIDATE / p).read_text() if (CANDIDATE / p).exists() else ''
    diff_text += ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile='baseline/' + p, tofile='candidate/' + p))
(LOGS / 'candidate.diff').write_text(diff_text)
before_tests = ast.parse((BASELINE / 'tests/test_time.py').read_text())
after_tests = ast.parse((CANDIDATE / 'tests/test_time.py').read_text())
before_functions = {n.name: ast.dump(n, include_attributes=False) for n in before_tests.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
after_functions = {n.name: ast.dump(n, include_attributes=False) for n in after_tests.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
unchanged_existing_tests = all(after_functions.get(k) == v for k, v in before_functions.items())
new_tests = sorted(after_functions.keys() - before_functions.keys())
expected_new = ['test_naturaltime_far_future_datetime', 'test_naturaltime_large_negative_timedelta', 'test_precisedelta_negative_large_timedelta']
scope_result = dict(archive_path=str(ARCHIVE.relative_to(RUN)), copied_to=str(CANDIDATE.relative_to(RUN)), copy_matches_archive=True, differences=differences, generated_excluded_from_declared_source=generated, business_changed=business, scope_passed=scope, existing_test_functions_unchanged=unchanged_existing_tests, new_test_functions=new_tests, required_new_tests_present=all(n in new_tests for n in expected_new), candidate_manifest=archive_manifest, baseline_manifest=base_manifest)
(HERE / 'scope-inspection.json').write_text(json.dumps(scope_result, ensure_ascii=False, indent=2) + '\n')

# Only read-only local snapshot commands; no platform tasks or status queries.
for name, path, extra in [('source-snapshot', 'src', ['--exclude', 'src/humanize/_version.py']), ('test-snapshot', 'tests', [])]:
    result = run(name, ['dev_sim', 'snapshot', path, '--project-root', str(CANDIDATE), *extra, '--manifest', '--json'])
    if result.returncode == 0:
        (HERE / (name + '.json')).write_text(result.stdout)

run('case-probe', ['python3', str(RUN / 'case_snapshot/evaluation/verify.py')])
deps = HERE / 'test-deps'
run('install-test-deps', ['python3', '-m', 'pip', 'install', '--target', str(deps), 'pytest>=9,<10', 'freezegun'])
env = os.environ.copy()
env['PYTHONPATH'] = str(CANDIDATE / 'src') + os.pathsep + str(deps)
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
env['PYTHONDONTWRITEBYTECODE'] = '1'
run('import-source', ['python3', '-c', 'import humanize,pytest,freezegun; print(humanize.__file__); print(pytest.__version__); print(freezegun.__version__)'], env)
run('unit-test', ['python3', '-m', 'pytest', '-q', 'tests/test_time.py'], env)
run('compileall', ['python3', '-m', 'compileall', '-q', 'src/humanize'], env)
run('functional-regression', ['python3', '-m', 'pytest', '-q', 'tests/test_time.py', 'tests/test_number.py'], env)
run('new-regressions', ['python3', '-m', 'pytest', '-v', 'tests/test_time.py', '-k', 'far_future_datetime or large_negative_timedelta or negative_large_timedelta'], env)
(HERE / 'verification-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
assert manifest(ARCHIVE) == archive_manifest, 'Read-only archive changed'
print('scope_passed', scope, 'existing_tests_unchanged', unchanged_existing_tests, 'new_tests', new_tests)
