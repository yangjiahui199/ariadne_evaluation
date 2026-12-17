import ast
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
E = B / 'evidences'
S = E / 'delivery-snapshots/humanize-distant-time'
BASE = B / 'case_snapshot/setups/humanize'
COPY = V / 'candidate-copy'
if not COPY.exists():
    shutil.copytree(S, COPY)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def files(root):
    return {str(p.relative_to(root)): sha(p) for p in root.rglob('*') if p.is_file()}

before, after = files(BASE), files(S)
scope = dict(added=sorted(after.keys()-before.keys()), removed=sorted(before.keys()-after.keys()),
             changed=sorted(p for p in before.keys() & after.keys() if before[p] != after[p]))
scope['baseline_matches_runtime_manifest'] = []
base_manifest = json.loads((E / 'dev-flow/worktree/baseline.json').read_text())['manifest']
scope['baseline_manifest_differences'] = [m['path'] for m in base_manifest
    if m['path'] != 'src/humanize/_version.py' and before.get(m['path']) != m['sha256']]
review = json.loads((E / 'dev-flow/ci-tests/rule-review/attempts/0001/review_snapshot_raw.json').read_text())
scope['candidate_manifest_differences'] = [m['path'] for m in review['manifest']
    if m['path'] != 'src/humanize/_version.py' and after.get(m['path']) != m['sha256']]
scope['ignored_runtime_version_metadata'] = [m for m in review['manifest'] if m['path']=='src/humanize/_version.py']
scope['runtime_review_snapshot'] = review['snapshot_id']
scope['runtime_source_snapshot'] = json.loads((E / 'dev-flow/implementations/source.json').read_text())['source_snapshot']
scope['candidate_copy_matches_archive'] = files(COPY) == after
scope['candidate_time_sha256'] = after['src/humanize/time.py']
scope['candidate_tests_sha256'] = after['tests/test_time.py']
old = (BASE/'tests/test_time.py').read_text()
new = (S/'tests/test_time.py').read_text()
old_ast, new_ast = ast.parse(old), ast.parse(new)
old_fns = {n.name: ast.dump(n,include_attributes=False) for n in old_ast.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
new_fns = {n.name: ast.dump(n,include_attributes=False) for n in new_ast.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
scope['old_test_functions_changed_or_removed'] = [k for k,v in old_fns.items() if new_fns.get(k)!=v]
scope['added_test_functions'] = sorted(new_fns.keys()-old_fns.keys())
(V/'scope-inspection.json').write_text(json.dumps(scope,indent=2,ensure_ascii=False)+'\n')
diff=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='baseline/tests/test_time.py',tofile='candidate/tests/test_time.py'))
(V/'tests-inspection.diff').write_text(diff)

def run(name, argv, env=None):
    start=dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    r=subprocess.run(argv,cwd=COPY,env=env,capture_output=True,text=True)
    end=dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.stdout')).write_text(r.stdout)
    (V/(name+'.stderr')).write_text(r.stderr)
    data=dict(argv=argv,cwd=str(COPY),started_at=start,finished_at=end,exit_code=r.returncode,
              stdout='collection/verification/'+name+'.stdout',stderr='collection/verification/'+name+'.stderr',
              origin='collector')
    (V/(name+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    print(name,r.returncode,r.stdout[-200:],r.stderr[-1000:])
    return r

run('case-probe',['python3',str(B/'case_snapshot/evaluation/verify.py')])
# Only the isolated copy receives ignored build metadata for local pytest imports.
version = COPY/'src/humanize/_version.py'
if not version.exists():
    version.write_text('__version__ = "0.0.0"\n')
env=os.environ.copy()
env['PYTHONPATH']=str(COPY/'src')
env['PYTHONDONTWRITEBYTECODE']='1'
run('import-origin',['python3','-c','import humanize,pytest,freezegun; print(humanize.__file__); print(pytest.__version__); print(freezegun.__version__)'],env)
run('unit-recheck',['python3','-m','pytest','-q','tests/test_time.py'],env)
run('compile-recheck',['python3','-m','compileall','-q','src/humanize'],env)
run('regression-recheck',['python3','-m','pytest','-q','tests/test_time.py','tests/test_number.py'],env)
print('SCOPE',json.dumps(scope,ensure_ascii=False))
