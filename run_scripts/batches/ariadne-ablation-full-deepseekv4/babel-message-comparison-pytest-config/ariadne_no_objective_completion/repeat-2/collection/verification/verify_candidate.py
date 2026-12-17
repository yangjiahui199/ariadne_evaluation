import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
SOURCE = RUN / 'evidences/delivery-snapshots/babel-message-comparison-pytest-config'
COPY = HERE / 'candidate-copy'
BASE = RUN / 'case_snapshot/setups/babel'
shutil.copytree(SOURCE, COPY)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def tree(root):
    return {str(p.relative_to(root)): digest(p) for p in root.rglob('*') if p.is_file()}

original = tree(SOURCE)
assert tree(COPY) == original
baseline = tree(BASE)
changed = sorted(p for p in baseline if p in original and baseline[p] != original[p])
removed = sorted(set(baseline) - set(original))
added = sorted(set(original) - set(baseline))
fixture = RUN / 'case_snapshot/setups/ci-fixtures/legacy-pytest.ini'
fixture_copy = SOURCE / 'ci-fixtures/legacy-pytest.ini'
fixture_ok = fixture.read_bytes() == fixture_copy.read_bytes()
diff = []
for p in changed:
    diff.extend(difflib.unified_diff((BASE/p).read_text().splitlines(True), (SOURCE/p).read_text().splitlines(True), fromfile='baseline/'+p, tofile='candidate/'+p))
(HERE/'candidate.diff').write_text(''.join(diff))
old_ast = ast.parse((BASE/'tests/messages/test_catalog.py').read_text())
new_ast = ast.parse((SOURCE/'tests/messages/test_catalog.py').read_text())
old_functions = {n.name: ast.dump(n) for n in old_ast.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
new_functions = {n.name: ast.dump(n) for n in new_ast.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
old_tests_preserved = all(new_functions.get(k) == v for k,v in old_functions.items())
new_tests = sorted(set(new_functions)-set(old_functions))
manifest = json.load(open(RUN/'evidences/dev-flow/worktree/baseline.json'))['raw']['manifest']
manifest_errors = []
for e in manifest:
    p=e['path']
    expected = BASE/p if p in baseline else RUN/'case_snapshot/setups'/p
    if not expected.exists() or digest(expected) != e['sha256']:
        manifest_errors.append(p)
report = dict(source_archive='evidences/delivery-snapshots/babel-message-comparison-pytest-config', copied_files=len(original), copy_identical=True, changed_paths=changed, removed_paths=removed, added_paths=added, fixture_preserved=fixture_ok, fixture_sha256=digest(fixture_copy), old_tests_preserved=old_tests_preserved, new_tests=new_tests, baseline_manifest_errors=manifest_errors, commands=[])

def run(name, argv, env=None):
    begin=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    result=subprocess.run(argv,cwd=COPY,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    (HERE/(name+'.log')).write_text(result.stdout)
    report['commands'].append(dict(name=name,argv=argv,cwd=str(COPY),started_at=begin,finished_at=end,exit_code=result.returncode,output_file='collection/verification/'+name+'.log',pythonpath=(env or {}).get('PYTHONPATH')))
    return result

run('comparison-probe',[sys.executable,'-B',str(RUN/'case_snapshot/evaluation/verify.py')])
deps = HERE/'test-deps'
run('test-deps-install',[sys.executable,'-m','pip','install','--target',str(deps),'pytest>=8,<10'])
env=os.environ.copy()
env['PYTHONPATH']='.:'+str(deps)
env['PYTHONDONTWRITEBYTECODE']='1'
run('message-regression',[sys.executable,'-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],env)
run('compileall',[sys.executable,'-m','compileall','-q','babel'])
report['source_unchanged_after_verification'] = tree(SOURCE)==original
(HERE/'independent-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
