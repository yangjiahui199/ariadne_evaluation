import ast
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

V=Path(__file__).resolve().parent
R=V.parents[1]
I=json.loads((R/'collection/collect-input.json').read_text())
S=R/I['delivery_snapshots'][0]['path']
C=V/'candidate-copy'
if not C.exists(): shutil.copytree(S,C,symlinks=True)
def filemap(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts and p.name!='.coverage'}
baseline=filemap(R/'case_snapshot/setups/babel')
for k,v in filemap(R/'case_snapshot/setups/ci-fixtures').items():baseline['ci-fixtures/'+k]=v
current=filemap(S)
changed=sorted(k for k in baseline.keys()&current.keys() if baseline[k]!=current[k])
added=sorted(current.keys()-baseline.keys());removed=sorted(baseline.keys()-current.keys())
diff=''
for k in changed:
    bp=(R/'case_snapshot/setups/ci-fixtures'/k.removeprefix('ci-fixtures/')) if k.startswith('ci-fixtures/') else R/'case_snapshot/setups/babel'/k
    diff+=''.join(difflib.unified_diff(bp.read_text().splitlines(True),(S/k).read_text().splitlines(True),fromfile='baseline/'+k,tofile='candidate/'+k))
(V/'scope.diff').write_text(diff)
def dump_ast(path):return ast.parse(path.read_text())
def strip_comparisons(tree):
    for node in tree.body:
        if isinstance(node,ast.ClassDef) and node.name=='Message':
            node.body=[x for x in node.body if not (isinstance(x,ast.FunctionDef) and x.name in ['__gt__','__lt__','__ge__','__le__','__eq__','__ne__'])]
    return ast.dump(tree,include_attributes=False)
production_only_comparisons=strip_comparisons(dump_ast(R/'case_snapshot/setups/babel/babel/messages/catalog.py'))==strip_comparisons(dump_ast(S/'babel/messages/catalog.py'))
bt=dump_ast(R/'case_snapshot/setups/babel/tests/messages/test_catalog.py')
ct=dump_ast(S/'tests/messages/test_catalog.py')
bfunc={x.name:ast.dump(x,include_attributes=False) for x in bt.body if isinstance(x,(ast.FunctionDef,ast.ClassDef))}
cfunc={x.name:ast.dump(x,include_attributes=False) for x in ct.body if isinstance(x,(ast.FunctionDef,ast.ClassDef))}
old_tests_preserved=all(cfunc.get(k)==v for k,v in bfunc.items())
new_tests=sorted(cfunc.keys()-bfunc.keys())
report=dict(snapshot_archive=str(S.relative_to(R)),snapshot_files_identical_in_copy=filemap(C)==current,changed_files=changed,added_files=added,removed_files=removed,fixture_unchanged=current.get('ci-fixtures/legacy-pytest.ini')==baseline.get('ci-fixtures/legacy-pytest.ini'),production_only_comparisons=production_only_comparisons,old_tests_preserved=old_tests_preserved,new_tests=new_tests,scope_passed=not added and not removed and set(changed)<={'babel/messages/catalog.py','tests/messages/test_catalog.py','CHANGES.rst'} and production_only_comparisons and old_tests_preserved)
(V/'scope-report.json').write_text(json.dumps(report,indent=2))
records=[]
def run(name,argv,env=None,display=None):
    start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    p=subprocess.run(argv,cwd=C,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text('command: '+(display or ' '.join(argv))+'\ncwd: '+str(C)+'\nstarted_at: '+start+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\nfinished_at: '+end+'\n')
    records.append(dict(name=name,argv=argv,command=display or ' '.join(argv),started_at=start,finished_at=end,exit_code=p.returncode,log='collection/verification/'+name+'.log'))
    (V/'verification-runs.json').write_text(json.dumps(records,indent=2))
    print(name,p.returncode,p.stdout[-900:],flush=True)
    return p.returncode
run('comparison-probe',[sys.executable,'-B',str(R/'case_snapshot/evaluation/verify.py')],display='python3 -B '+str(R/'case_snapshot/evaluation/verify.py'))
deps=V/'test-deps'
deps.mkdir(exist_ok=True)
run('test-deps-install',[sys.executable,'-m','pip','install','--target',str(deps),'pytest>=8,<10','freezegun'])
env=os.environ.copy();env['PYTHONPATH']='.:'+str(deps);env['PYTHONDONTWRITEBYTECODE']='1';env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
command='PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_'
run('message-unit-test',[sys.executable,'-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],env,command)
run('local-compileall',[sys.executable,'-m','compileall','-q','babel'])
run('message-regression',[sys.executable,'-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],env,command)
