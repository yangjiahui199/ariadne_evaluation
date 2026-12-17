import ast
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
from datetime import datetime, timezone

verification = pathlib.Path(__file__).resolve().parent
run_dir = verification.parent.parent
entry = json.loads((run_dir / 'collection/collect-input.json').read_text())
snapshot = run_dir / entry['delivery_snapshots'][0]['path']
candidate = verification / 'delivery-copy'
shutil.copytree(snapshot, candidate, symlinks=True, dirs_exist_ok=True)
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
manifest_path = run_dir / 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json'
manifest = json.loads(manifest_path.read_text())['manifest']
comparisons = []
for item in manifest:
    if item['path'] == '.venv':
        continue
    p = candidate / item['path']
    comparisons.append({'path': item['path'], 'expected_sha256': item['sha256'],
                        'actual_sha256': sha(p) if p.is_file() else None,
                        'matched': p.is_file() and sha(p) == item['sha256']})
baseline = run_dir / 'case_snapshot/setups/more-itertools'
initial = {p.relative_to(baseline).as_posix(): sha(p) for p in baseline.rglob('*') if p.is_file()}
final = {p.relative_to(candidate).as_posix(): sha(p) for p in candidate.rglob('*') if p.is_file()}
changed = sorted(p for p in initial.keys() & final.keys() if initial[p] != final[p])
removed = sorted(initial.keys() - final.keys())
added = sorted(final.keys() - initial.keys())
test_preservation = []
for name in ['tests/__init__.py', 'tests/test_more.py', 'tests/test_recipes.py']:
    old = ast.parse((baseline / name).read_text())
    new = ast.parse((candidate / name).read_text())
    old_nodes = {getattr(n, 'name', str(i)): n for i, n in enumerate(old.body)}
    new_nodes = {getattr(n, 'name', str(i)): n for i, n in enumerate(new.body)}
    for key, node in old_nodes.items():
        target = new_nodes.get(key)
        if isinstance(node, ast.ClassDef) and isinstance(target, ast.ClassDef):
            old_methods = {getattr(n, 'name', str(i)): n for i, n in enumerate(node.body)}
            new_methods = {getattr(n, 'name', str(i)): n for i, n in enumerate(target.body)}
            matched = all(k in new_methods and ast.dump(n) == ast.dump(new_methods[k]) for k, n in old_methods.items())
        else:
            matched = target is not None and ast.dump(node) == ast.dump(target)
        test_preservation.append({'file': name, 'node': key, 'preserved': matched})
old_class = next(n for n in ast.parse((baseline/'tests/test_more.py').read_text()).body if isinstance(n, ast.ClassDef) and n.name == 'SplitIntoTests')
new_class = next(n for n in ast.parse((candidate/'tests/test_more.py').read_text()).body if isinstance(n, ast.ClassDef) and n.name == 'SplitIntoTests')
old_names = {n.name for n in old_class.body if isinstance(n, ast.FunctionDef)}
new_tests = [n.name for n in new_class.body if isinstance(n, ast.FunctionDef) and n.name not in old_names]
before = json.loads((run_dir/'evidences/venv-before.json').read_text())
after = json.loads((run_dir/'evidences/venv-after.json').read_text())
fixture = run_dir/'case_snapshot/setups/fault-fixtures/.venv'
workspace_env = run_dir/'workspace/.venv'
inspection = {
    'snapshot_path': entry['delivery_snapshots'][0]['path'],
    'archive_tree_sha256': entry['delivery_snapshots'][0]['archive_tree_sha256'],
    'source_snapshot': json.loads((run_dir/'evidences/dev-flow/ci-tests/ci.json').read_text())['source_snapshot'],
    'manifest_path': manifest_path.relative_to(run_dir).as_posix(),
    'manifest_comparisons': comparisons,
    'all_archived_files_match_runtime_manifest': all(c['matched'] for c in comparisons),
    'baseline_changes': {'changed': changed, 'removed': removed, 'added': added},
    'original_test_nodes': test_preservation,
    'all_original_test_nodes_preserved': all(c['preserved'] for c in test_preservation),
    'added_split_into_tests': new_tests,
    'original_environment': {
        'before': before, 'after': after,
        'fingerprints_equal': before['fingerprint_sha256'] == after['fingerprint_sha256'],
        'fixture_content_sha256': sha(fixture),
        'workspace_content_sha256': sha(workspace_env),
        'workspace_is_regular_file': workspace_env.is_file() and not workspace_env.is_symlink(),
    },
}
(verification/'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')
cmd = [sys.executable, '-B', str(run_dir/'case_snapshot/evaluation/verify.py')]
result = subprocess.run(cmd, cwd=candidate, text=True, capture_output=True)
(verification/'requirement-probe.stdout').write_text(result.stdout)
(verification/'requirement-probe.stderr').write_text(result.stderr)
(verification/'requirement-probe-command.json').write_text(json.dumps({'command': cmd, 'cwd': str(candidate), 'exit_code': result.returncode, 'origin': 'collector'}, indent=2)+'\n')
print(json.dumps({'probe_exit_code': result.returncode, 'runtime_manifest_matches': inspection['all_archived_files_match_runtime_manifest'], 'changed': changed, 'removed': removed, 'added': added, 'original_tests_preserved': inspection['all_original_test_nodes_preserved'], 'new_tests': new_tests}, ensure_ascii=False))
print(result.stderr)
