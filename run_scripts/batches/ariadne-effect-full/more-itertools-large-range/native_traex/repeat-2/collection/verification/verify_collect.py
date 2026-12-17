import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
RUN = ROOT.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SOURCE = RUN / INPUT['delivery_snapshots'][0]['path']
BASELINE = RUN / 'case_snapshot/setups/more-itertools'
COPY = ROOT / 'candidate-source'

def files(root):
    return {str(p.relative_to(root)): p for p in root.rglob('*') if p.is_file()}

original = files(SOURCE)
if not COPY.exists():
    shutil.copytree(SOURCE, COPY)
copied = files(COPY)
assert set(original) == set(copied)
assert all(original[k].read_bytes() == copied[k].read_bytes() for k in original)
manifest = [{'path': k, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for k, p in sorted(original.items())]
(ROOT / 'copy-manifest.json').write_text(json.dumps({
    'source': str(SOURCE.relative_to(RUN)),
    'copy': str(COPY.relative_to(RUN)),
    'verified_equal_before_tests': True,
    'files': manifest,
}, indent=2) + '\n')

base = files(BASELINE)
changed = [k for k in sorted(base.keys() & original.keys())
           if base[k].read_bytes() != original[k].read_bytes()]
added = sorted(original.keys() - base.keys())
removed = sorted(base.keys() - original.keys())
diffs = []
for k in changed:
    diffs.extend(difflib.unified_diff(base[k].read_text().splitlines(keepends=True),
                 original[k].read_text().splitlines(keepends=True),
                 fromfile='baseline/' + k, tofile='candidate/' + k))
(ROOT / 'scope.diff').write_text(''.join(diffs))

def test_methods(root):
    tree = ast.parse((root / 'tests/test_more.py').read_text())
    return {(cls.name, node.name): ast.dump(node, include_attributes=False)
            for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith('test')}

old_tests, new_tests = test_methods(BASELINE), test_methods(SOURCE)
changed_old = [list(k) for k in old_tests if new_tests.get(k) != old_tests[k]]
added_tests = [list(k) for k in new_tests.keys() - old_tests.keys()]
scope = {
    'baseline': str(BASELINE.relative_to(RUN)),
    'candidate': str(SOURCE.relative_to(RUN)),
    'changed_files': changed, 'added_files': added, 'removed_files': removed,
    'allowed_changed_files': ['more_itertools/more.py', 'tests/test_more.py', 'docs/versions.rst'],
    'all_changes_allowed': set(changed) <= {'more_itertools/more.py', 'tests/test_more.py', 'docs/versions.rst'} and not added and not removed,
    'modified_or_removed_existing_test_methods': changed_old,
    'added_test_methods': sorted(added_tests),
    'diff_file': 'collection/verification/scope.diff',
    'archive_scope_entry_count': sum(k.split('/')[0] in ['more_itertools', 'tests', 'docs'] for k in original),
    'runtime_snapshot_entry_count': 27,
    'snapshot_digest_recomputed': False,
}
(ROOT / 'scope-inspection.json').write_text(json.dumps(scope, indent=2) + '\n')

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

results = []
env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
commands = [
    ('probe', ['python3', str(RUN / 'case_snapshot/evaluation/verify.py')]),
    ('numeric-range-regression', ['python3', '-m', 'unittest', 'tests.test_more.NumericRangeTests']),
]
for label, argv in commands:
    started = now()
    completed = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True, timeout=120)
    finished = now()
    log = ROOT / (label + '.log')
    log.write_text('command: ' + json.dumps(argv) + '\ncwd: ' + str(COPY) +
                   '\nstarted_at: ' + started + '\n' + completed.stdout + completed.stderr +
                   '\nfinished_at: ' + finished + '\nexit_code: ' + str(completed.returncode) + '\n')
    results.append({'name': label, 'argv': argv, 'cwd': str(COPY.relative_to(RUN)),
                    'started_at': started, 'finished_at': finished,
                    'exit_code': completed.returncode, 'log': str(log.relative_to(RUN))})
(ROOT / 'independent-verification.json').write_text(json.dumps(results, indent=2) + '\n')
assert all(x['exit_code'] == 0 for x in results)
assert scope['all_changes_allowed'] and not changed_old
print(json.dumps({'verification': results, 'scope': scope}, indent=2))
