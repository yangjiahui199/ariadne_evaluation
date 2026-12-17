import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
ROOT = HERE / 'candidate-worktree'
CASE = RUN / 'case_snapshot'
UPSTREAM = CASE / 'setups/more-itertools'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def entries(root, paths, excludes=()):
    items = {}
    for name in paths:
        p = root / name
        for f in ([p] if p.is_file() else p.rglob('*')):
            rel = f.relative_to(root).as_posix()
            if any(rel == ex or rel.startswith(ex + '/') for ex in excludes):
                continue
            if f.is_symlink():
                items[rel] = {'path': rel, 'type': 'symlink', 'sha256': sha(os.readlink(f).encode())}
            elif f.is_file():
                items[rel] = {'path': rel, 'type': 'file', 'sha256': sha(f.read_bytes())}
    return [items[k] for k in sorted(items)]

def snapshot(manifest):
    return sha(b'dev_sim.snapshot/v1\n' + json.dumps(manifest, ensure_ascii=False, separators=(',', ':')).encode())

source_paths = ['more_itertools', 'pyproject.toml', 'setup.cfg', 'tox.ini', 'Makefile', 'MANIFEST.in', 'requirements']
source_entries = entries(ROOT, source_paths, ['more_itertools/__pycache__'])
test_entries = entries(ROOT, ['tests'], ['tests/__pycache__'])
upstream_entries = entries(UPSTREAM, source_paths, ['more_itertools/__pycache__'])
declared = json.loads((RUN / 'evidences/dev-flow/implementations/source.json').read_text())
all_candidate = {x['path']: x for x in entries(ROOT, ['.'])}
all_upstream = {x['path']: x for x in entries(UPSTREAM, ['.'])}
changed = sorted(k for k in all_candidate.keys() & all_upstream.keys() if all_candidate[k] != all_upstream[k])
added = sorted(all_candidate.keys() - all_upstream.keys())
removed = sorted(all_upstream.keys() - all_candidate.keys())

def test_methods(path):
    tree = ast.parse(path.read_text())
    return {c.name + '.' + n.name: ast.dump(n, include_attributes=False)
            for c in tree.body if isinstance(c, ast.ClassDef)
            for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')}

old_tests = test_methods(UPSTREAM / 'tests/test_more.py')
new_tests = test_methods(ROOT / 'tests/test_more.py')
report = {
    'copied_from': 'evidences/delivery-snapshots/more-itertools-large-range',
    'candidate_root': str(ROOT),
    'source_snapshot': snapshot(source_entries),
    'declared_source_snapshot': declared['source_snapshot'],
    'source_snapshot_matches': snapshot(source_entries) == declared['source_snapshot'],
    'test_snapshot': snapshot(test_entries),
    'declared_test_snapshot': declared['test_snapshot'],
    'test_snapshot_matches': snapshot(test_entries) == declared['test_snapshot'],
    'upstream_source_snapshot': snapshot(upstream_entries),
    'upstream_more_py_sha256': sha((UPSTREAM / 'more_itertools/more.py').read_bytes()),
    'changed_files': changed, 'added_files': added, 'removed_files': removed,
    'scope_passed': set(changed) <= {'more_itertools/more.py', 'tests/test_more.py', 'docs/versions.rst'} and not added and not removed,
    'removed_test_methods': sorted(old_tests.keys() - new_tests.keys()),
    'changed_existing_test_methods': sorted(k for k in old_tests.keys() & new_tests.keys() if old_tests[k] != new_tests[k]),
    'added_test_methods': sorted(new_tests.keys() - old_tests.keys()),
    'source_manifest': source_entries, 'test_manifest': test_entries,
}
(HERE / 'snapshot-and-scope.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')

commands = [
    ('case-probe', [sys.executable, str(CASE / 'evaluation/verify.py')]),
    ('numericrange-regression', [sys.executable, '-m', 'unittest', '-v', 'tests.test_more.NumericRangeTests']),
    ('unittest-discover', [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests']),
    ('compileall', [sys.executable, '-m', 'compileall', '-q', 'more_itertools']),
]
results = []
for name, command in commands:
    started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    ended = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    log = HERE / (name + '.log')
    log.write_text('command: ' + ' '.join(command) + '\ncwd: ' + str(ROOT) + '\norigin: collector\nstarted_at: ' + started + '\n' + proc.stdout + proc.stderr + '\nexit_code: ' + str(proc.returncode) + '\nfinished_at: ' + ended + '\n')
    results.append({'name': name, 'command': command, 'cwd': str(ROOT), 'origin': 'collector', 'started_at': started, 'finished_at': ended, 'exit_code': proc.returncode, 'log': log.relative_to(RUN).as_posix()})
(HERE / 'independent-validation.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'scope': report['scope_passed'], 'source_matches': report['source_snapshot_matches'], 'test_matches': report['test_snapshot_matches'], 'upstream_snapshot': report['upstream_source_snapshot'], 'validation': [{k: x[k] for k in ['name', 'exit_code']} for x in results]}, ensure_ascii=False))
