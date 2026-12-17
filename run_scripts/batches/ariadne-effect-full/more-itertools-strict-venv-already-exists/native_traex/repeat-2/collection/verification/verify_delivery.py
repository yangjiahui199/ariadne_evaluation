import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SOURCE = RUN / INPUT['delivery_snapshots'][0]['path']
CASE = RUN / 'case_snapshot'
COPY = HERE / 'delivery-copy'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def manifest(root, scopes):
    entries = []
    for scope in scopes:
        for p in sorted((root / scope).rglob('*')):
            if '__pycache__' in p.parts:
                continue
            if p.is_symlink():
                entries.append(dict(path=p.relative_to(root).as_posix(), type='symlink', sha256=sha(os.readlink(p).encode())))
            elif p.is_file():
                entries.append(dict(path=p.relative_to(root).as_posix(), type='file', sha256=sha(p.read_bytes())))
    entries.sort(key=lambda x: x['path'])
    return entries

def snapshot(entries):
    return sha(b'dev_sim.snapshot/v1\n' + json.dumps(entries, separators=(',', ':'), ensure_ascii=False).encode())

shutil.copytree(SOURCE, COPY, symlinks=True)
base = HERE / 'baseline-copy'
shutil.copytree(CASE / 'setups/more-itertools', base, symlinks=True)
shutil.copytree(CASE / 'setups/scripts', base / 'scripts', symlinks=True)
scopes = ['more_itertools', 'tests', 'scripts']
candidate_manifest = manifest(COPY, scopes)
baseline_manifest = manifest(base, scopes)
changed = []
for p in sorted(COPY.rglob('*')):
    if not p.is_file() or p.is_symlink():
        continue
    rel = p.relative_to(COPY).as_posix()
    original = base / rel
    if not original.exists() or original.read_bytes() != p.read_bytes():
        changed.append(rel)
missing = [p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file() and not (COPY / p.relative_to(base)).exists()]

def test_methods(root):
    tree = ast.parse((root / 'tests/test_more.py').read_text())
    return {f'{c.name}.{m.name}': ast.dump(m, include_attributes=False)
            for c in tree.body if isinstance(c, ast.ClassDef)
            for m in c.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith('test_')}

old = test_methods(base)
new = test_methods(COPY)
report = {
    'source_path': INPUT['delivery_snapshots'][0]['path'],
    'copy_path': COPY.relative_to(RUN).as_posix(),
    'candidate_snapshot_id': snapshot(candidate_manifest),
    'baseline_snapshot_id': snapshot(baseline_manifest),
    'candidate_manifest': candidate_manifest,
    'baseline_manifest': baseline_manifest,
    'changed_files': changed,
    'missing_files': missing,
    'old_test_methods': len(old),
    'removed_or_changed_old_test_methods': [k for k, v in old.items() if new.get(k) != v],
    'added_test_methods': sorted(new.keys() - old.keys()),
    'test_recipes_unchanged': (base / 'tests/test_recipes.py').read_bytes() == (COPY / 'tests/test_recipes.py').read_bytes(),
    'create_env_tool_unchanged': (base / 'scripts/create_env.py').read_bytes() == (COPY / 'scripts/create_env.py').read_bytes(),
    'hash_algorithm_evidence': 'session JSONL line 463; archived dev_sim snapshot.js lines 94-96',
}
cmd = [sys.executable, '-B', str(CASE / 'evaluation/verify.py')]
report['verification_command'] = cmd
report['verification_started_at'] = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
proc = subprocess.run(cmd, cwd=COPY, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
(HERE / 'requirement-probe.log').write_text(proc.stdout)
report['verification_finished_at'] = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
report['verification_exit_code'] = proc.returncode
(HERE / 'delivery-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if not k.endswith('_manifest')}, ensure_ascii=False, indent=2))
print(proc.stdout)
