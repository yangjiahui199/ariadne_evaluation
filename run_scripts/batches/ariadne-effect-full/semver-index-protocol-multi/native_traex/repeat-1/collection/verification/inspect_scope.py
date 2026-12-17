import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
gitdir = ROOT / 'workspace/.git'
commands = []

def git(*args):
    cmd = ['git', '--git-dir=' + str(gitdir), *args]
    p = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    commands.append({'argv': cmd, 'exit_code': p.returncode, 'stderr': p.stderr.decode()})
    if p.returncode:
        raise RuntimeError(p.stderr.decode())
    return p.stdout

# The original runner-created baseline commit is inspected read-only; no tests
# or modifying Git operations are executed against the original workspace.
commit = git('rev-list', '--max-parents=0', 'HEAD').decode().strip()
paths = git('ls-tree', '-r', '--name-only', commit).decode().splitlines()
original = {p: git('show', commit + ':' + p) for p in paths}
result = {'baseline_commit': commit, 'baseline_file_count': len(original), 'deliveries': {}}
allowed = {'src/semver/version.py', 'tests/test_index.py', 'changelog.d/pr503.feature.rst', 'docs/usage/access-parts-through-index.rst'}
for root in sorted((ROOT / 'evidences/delivery-snapshots').iterdir()):
    files = {str(p.relative_to(root)): (os.readlink(p).encode() if p.is_symlink() else p.read_bytes()) for p in root.rglob('*') if p.is_file() or p.is_symlink()}
    changed = sorted(p for p in set(files) | set(original) if files.get(p) != original.get(p))
    result['deliveries'][root.name] = {'changed_files_vs_run_baseline': changed, 'changes_within_allowed_scope': set(changed) <= allowed, 'protected_files_unchanged': all(files.get(p) == data for p,data in original.items() if p not in allowed)}

def tree_without_docstring(data):
    tree = ast.parse(data)
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str):
            n.body.pop(0)
    return ast.dump(tree, include_attributes=False)

a = (ROOT / 'evidences/delivery-snapshots/regression-tests/src/semver/version.py').read_bytes()
b = (ROOT / 'evidences/delivery-snapshots/documentation/src/semver/version.py').read_bytes()
result['t7_only_docstring_behavior_unchanged'] = tree_without_docstring(a) == tree_without_docstring(b)
result['commands'] = commands
(HERE / 'scope-inspection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
print(json.dumps({k:v for k,v in result.items() if k != 'commands'}, ensure_ascii=False))
