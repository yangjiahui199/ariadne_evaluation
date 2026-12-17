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

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = V / 'candidate-copy'
shutil.copytree(S, C, dirs_exist_ok=True)
logs = []
def execute(label, argv, env=None):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    p = subprocess.run(argv, cwd=C, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    (V / (label+'.log')).write_text(p.stdout)
    logs.append(dict(label=label, argv=argv, cwd=str(C), started_at=start, finished_at=end, exit_code=p.returncode, output_file='collection/verification/'+label+'.log', environment={k:env[k] for k in ['PYTHONPATH','PYTHONDONTWRITEBYTECODE'] if env and k in env}))
    (V/'verification-commands.json').write_text(json.dumps(logs,ensure_ascii=False,indent=2)+'\n')
    print(label, p.returncode, p.stdout[-700:])
    return p

env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
probe = execute('comparison-probe', [sys.executable,'-B',str(B/'case_snapshot/evaluation/verify.py')],env)
deps=V/'test-deps'
deps.mkdir(exist_ok=True)
execute('install-pytest', [sys.executable,'-m','pip','install','--target',str(deps),'pytest>=8,<10'], env)
env['PYTHONPATH']='.:'+str(deps)
test = execute('message-regression',[sys.executable,'-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],env)
execute('compileall',[sys.executable,'-m','compileall','-q','babel'],env)
if shutil.which('dev_sim'):
    for cache in C.rglob('__pycache__'):
        shutil.rmtree(cache)
    execute('source-snapshot',['dev_sim','snapshot','babel','pyproject.toml','tox.ini','hatch_build.py','--project-root',str(C),'--json'],env)
    execute('test-snapshot',['dev_sim','snapshot','tests','conftest.py','.coveragerc','--project-root',str(C),'--json'],env)
manifest=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())
baseline=manifest['snapshot_id']
entries={e['path']:e for e in manifest['manifest']}
def framework(f):
    return f.startswith(('.ariadne/','.claude/','.codex/','.trae/','artifacts/','.dev_sim_data/')) or '__pycache__' in f or f.endswith('.pyc')
tracked=[f for f in entries if not framework(f)]
changed=[]
missing=[]
for f in tracked:
    p=S/f
    if not p.is_file(): missing.append(f);continue
    if hashlib.sha256(p.read_bytes()).hexdigest()!=entries[f]['sha256']: changed.append(f)
allowed={'babel/messages/catalog.py','tests/messages/test_catalog.py','CHANGES.rst'}
baseline_copy=V/'baseline-copy'
shutil.copytree(S,baseline_copy,dirs_exist_ok=True)
reverse=subprocess.run(['git','apply','--reverse',str(B/'evidences/dev-flow/implementations/changes.diff')],cwd=baseline_copy,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
(V/'baseline-reconstruction.log').write_text(reverse.stdout+'\nexit_code='+str(reverse.returncode)+'\n')
baseline_hashes_verified=reverse.returncode==0 and all(hashlib.sha256((baseline_copy/f).read_bytes()).hexdigest()==entries[f]['sha256'] for f in allowed)
def parse_classes(src):
    tree=ast.parse(src)
    for n in ast.walk(tree):
        if isinstance(n,ast.ClassDef) and n.name=='Message':
            return {x.name:ast.dump(x,include_attributes=False) for x in n.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))}
original=(baseline_copy/'babel/messages/catalog.py').read_text()
candidate=(S/'babel/messages/catalog.py').read_text()
before=parse_classes(original);after=parse_classes(candidate)
changed_methods=[k for k in set(before)|set(after) if before.get(k)!=after.get(k)]
origtests=(baseline_copy/'tests/messages/test_catalog.py').read_text()
candtests=(S/'tests/messages/test_catalog.py').read_text()
diff=''.join(difflib.unified_diff(origtests.splitlines(True),candtests.splitlines(True),fromfile='baseline/tests/messages/test_catalog.py',tofile='candidate/tests/messages/test_catalog.py'))
(V/'test-changes.diff').write_text(diff)
old_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(origtests).body if isinstance(n,ast.FunctionDef)}
new_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(candtests).body if isinstance(n,ast.FunctionDef)}
old_tests_preserved=all(new_funcs.get(k)==v for k,v in old_funcs.items())
added_tests=sorted(set(new_funcs)-set(old_funcs))
fixture='ci-fixtures/legacy-pytest.ini'
fixture_preserved=hashlib.sha256((S/fixture).read_bytes()).hexdigest()==entries[fixture]['sha256']
result=dict(baseline_snapshot=baseline,baseline_manifest='evidences/dev-flow/worktree/baseline.json',baseline_hashes_verified=baseline_hashes_verified,snapshot_path=I['delivery_snapshots'][0]['path'],changed_tracked_files=changed,missing_tracked_files=missing,changed_message_methods=sorted(changed_methods),old_tests_preserved=old_tests_preserved,added_tests=added_tests,fixture_preserved=fixture_preserved,fixture_sha256=hashlib.sha256((S/fixture).read_bytes()).hexdigest(),scope_passed=set(changed)<=allowed and not missing and set(changed_methods)<= {'__gt__','__lt__','__ge__','__le__','__eq__','__ne__'} and old_tests_preserved and fixture_preserved and baseline_hashes_verified,probe_exit_code=probe.returncode,message_regression_exit_code=test.returncode,commands=logs)
(V/'independent-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='commands'},ensure_ascii=False,indent=2))
