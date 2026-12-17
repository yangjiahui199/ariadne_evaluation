import difflib
import hashlib
import json
import os
import pathlib
import subprocess
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
CANDIDATE = HERE / 'candidate-workspace'
BASELINE = HERE / 'baseline-workspace'
records = []

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

def execute(name, command, cwd=CANDIDATE, env=None):
    start = now()
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True)
    end = now()
    record = dict(name=name, command=command, cwd=str(cwd.relative_to(RUN)),
                  started_at=start, finished_at=end, exit_code=result.returncode)
    (HERE / (name + '.log')).write_text(
        json.dumps(record, ensure_ascii=False) + '\nSTDOUT\n' + result.stdout +
        '\nSTDERR\n' + result.stderr, encoding='utf-8')
    records.append(record)
    return result

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

baseline_files = manifest(BASELINE)
candidate_files = manifest(CANDIDATE)
changed = [p for p in sorted(baseline_files) if candidate_files.get(p) != baseline_files[p]]
added = [p for p in sorted(candidate_files) if p not in baseline_files]
allowed = ['CHANGELOG.rst', 'src/packaging/_parser.py', 'tests/test_requirements.py']
violations = [p for p in changed if p not in allowed]
business_added = [p for p in added if not p.startswith(('.trae/', 'artifacts/', '.pytest_cache/'))]
scope = dict(changed_files=changed, added_files=added, violations=violations,
             business_added_files=business_added,
             baseline_manifest=baseline_files, candidate_manifest=candidate_files,
             allowed_paths=allowed)
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2))
diffs = []
for path in changed:
    if (CANDIDATE / path).exists():
        diffs.extend(difflib.unified_diff((BASELINE / path).read_text().splitlines(True),
                                        (CANDIDATE / path).read_text().splitlines(True),
                                        fromfile='baseline/' + path, tofile='candidate/' + path))
(HERE / 'candidate.diff').write_text(''.join(diffs))

execute('collector-client-version', ['dev_sim', '--version', '--json'])
execute('candidate-source-snapshot', ['dev_sim', 'snapshot', 'src', '--project-root', str(CANDIDATE), '--manifest', '--json'])
execute('baseline-source-snapshot', ['dev_sim', 'snapshot', 'src', '--project-root', str(BASELINE), '--manifest', '--json'], BASELINE)
execute('case-probe', ['python3', str(pathlib.Path(INPUT['case_root']) / 'evaluation/verify.py')])
deps = HERE / 'test-deps'
execute('test-dependencies', ['python3', '-m', 'pip', 'install', '--target', str(deps), 'pytest>=9,<10'])
env = os.environ.copy()
env['PYTHONPATH'] = str(CANDIDATE / 'src') + ':' + str(deps)
execute('requirements-tests', ['python3', '-m', 'pytest', '-q', 'tests/test_requirements.py'], env=env)
execute('compileall', ['python3', '-m', 'compileall', '-q', 'src/packaging'])
execute('functional-regression', ['python3', '-m', 'pytest', '-q', 'tests/test_requirements.py', 'tests/test_markers.py'], env=env)
execute('added-regression-tests', ['python3', '-m', 'pytest', '-q', 'tests/test_requirements.py', '-k',
        'arbitrary_version_next_to_normal_specifier or arbitrary_version_spaced_specifier_preserves_parts or error_on_invalid_specifier_after_arbitrary_version'], env=env)
(HERE / 'verification-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2))
print(json.dumps(dict(commands=[dict(name=r['name'], exit_code=r['exit_code']) for r in records],
                     changed_files=changed, violations=violations, business_added_files=business_added), ensure_ascii=False))
