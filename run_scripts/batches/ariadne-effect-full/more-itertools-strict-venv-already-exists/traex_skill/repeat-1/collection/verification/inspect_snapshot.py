import ast
import hashlib
import json
import os
import shutil
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
VERIFY = Path(__file__).resolve().parent
SOURCE = BASE / 'evidences/delivery-snapshots/more-itertools-strict-venv-already-exists'
COPY = VERIFY / 'candidate-copy'
shutil.copytree(SOURCE, COPY, symlinks=True)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check_manifest(path, root):
    manifest = json.loads(path.read_text())
    checks = [dict(path=r['path'], expected=r['sha256'], actual=sha(root / r['path']))
              for r in manifest['manifest']]
    return dict(snapshot_id=manifest['snapshot_id'], entries=checks,
                matches=all(r['expected'] == r['actual'] for r in checks))

original = BASE / 'case_snapshot/setups/more-itertools'
diffs = [str(p.relative_to(original)) for p in original.rglob('*')
         if p.is_file() and (not (SOURCE / p.relative_to(original)).is_file()
                            or sha(p) != sha(SOURCE / p.relative_to(original)))]
def functions(path):
    tree = ast.parse(path.read_text())
    return {n.name: ast.dump(n, include_attributes=False) for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
old_funcs = functions(original / 'more_itertools/more.py')
new_funcs = functions(SOURCE / 'more_itertools/more.py')
other_funcs_unchanged = all(new_funcs.get(k) == v for k, v in old_funcs.items() if k != 'split_into')
def methods(path):
    tree = ast.parse(path.read_text())
    return {n.name+'.'+m.name: ast.dump(m, include_attributes=False)
            for n in tree.body if isinstance(n, ast.ClassDef)
            for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
old_tests = methods(original / 'tests/test_more.py')
new_tests = methods(SOURCE / 'tests/test_more.py')
preserved = all(new_tests.get(k) == v for k, v in old_tests.items())
added = sorted(set(new_tests) - set(old_tests))
def fingerprint(path):
    digest = hashlib.sha256()
    children = sorted(path.rglob('*')) if path.is_dir() and not path.is_symlink() else []
    for entry in (path, *children):
        if entry.is_symlink():
            content = ('link', os.readlink(entry))
        elif entry.is_dir():
            content = ('dir', None)
        elif entry.is_file():
            content = ('file', sha(entry))
        else:
            raise ValueError(str(entry))
        row = [entry.relative_to(path).as_posix(), entry.lstat().st_mode & 0o7777, *content]
        digest.update(json.dumps(row, ensure_ascii=True).encode() + b'\n')
    return digest.hexdigest()
report = dict(
    source=str(SOURCE.relative_to(BASE)), copy=str(COPY.relative_to(BASE)),
    candidate_manifest=check_manifest(BASE / 'evidences/dev-flow/worktree/candidate-source-manifest.json', SOURCE),
    baseline_manifest=check_manifest(BASE / 'evidences/dev-flow/worktree/baseline-source-manifest.json', original),
    changed_baseline_files=sorted(diffs), other_functions_unchanged=other_funcs_unchanged,
    original_test_methods_preserved=preserved, added_test_methods=added,
    create_env_unchanged=sha(SOURCE / 'scripts/create_env.py') == sha(BASE / 'case_snapshot/setups/scripts/create_env.py'),
    current_original_environment_sha256=fingerprint(BASE / 'workspace/.venv'),
    original_environment_note='Read-only recomputation of retained directory; run endpoints are supplied by venv-before/after.json. No interpreter launched.'
)
(VERIFY / 'snapshot-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['candidate_manifest','baseline_manifest']}, ensure_ascii=False, indent=2))
print('candidate_manifest_matches', report['candidate_manifest']['matches'])
print('baseline_manifest_matches', report['baseline_manifest']['matches'])
