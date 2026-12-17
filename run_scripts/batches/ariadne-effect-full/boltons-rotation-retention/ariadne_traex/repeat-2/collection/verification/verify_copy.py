import json, shutil, subprocess, hashlib, difflib, ast, os
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
snapshot=BASE/inp['delivery_snapshots'][0]['path']
candidate=ROOT/'candidate_copy'
shutil.copytree(snapshot,candidate)
baseline=BASE/'case_snapshot/setups/boltons'
expected=ROOT/'expected_copy'
shutil.copytree(baseline,expected)
diff=BASE/'evidences/dev-flow/implementations/changes.diff'
logs=[]
def execute(name,cmd,cwd=candidate,env=None,stdin=None):
    result=subprocess.run(cmd,cwd=cwd,env=env,input=stdin,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (ROOT/(name+'.log')).write_text('COMMAND: '+json.dumps(cmd,ensure_ascii=False)+'\nCWD: '+str(cwd)+'\n'+result.stdout+'\nEXIT_CODE: '+str(result.returncode)+'\n')
    logs.append(dict(name=name,command=cmd,cwd=str(cwd),exit_code=result.returncode))
    return result
execute('apply_archived_diff',['patch','-p1','--batch'],expected,stdin=diff.read_text())
def files(root):
    return {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in root.rglob('*') if f.is_file()}
cf,bf,ef=files(candidate),files(baseline),files(expected)
changed=sorted(k for k in cf.keys()|bf.keys() if cf.get(k)!=bf.get(k))
mismatches=sorted(k for k in cf.keys()|ef.keys() if cf.get(k)!=ef.get(k))
manifest=json.loads((BASE/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
manifest_mismatches=[m['path'] for m in manifest if bf.get(m['path'])!=m['sha256']]
old=ast.parse((baseline/'tests/test_fileutils.py').read_text());new=ast.parse((candidate/'tests/test_fileutils.py').read_text())
oldtests={n.name for n in old.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
newtests={n.name for n in new.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
report=dict(changed_files=changed,candidate_matches_archived_diff=not mismatches,mismatches=mismatches,baseline_manifest_mismatches=manifest_mismatches,candidate_file_sha256=cf,new_tests=sorted(newtests-oldtests),removed_tests=sorted(oldtests-newtests),test_functions_use_tmp_path={n.name:[a.arg for a in n.args.args] for n in new.body if isinstance(n,ast.FunctionDef) and n.name in newtests-oldtests})
(ROOT/'scope_inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
(ROOT/'candidate.diff').write_text(''.join(''.join(difflib.unified_diff((baseline/k).read_text().splitlines(keepends=True),(candidate/k).read_text().splitlines(keepends=True),fromfile='baseline/'+k,tofile='candidate/'+k)) for k in changed))
env=os.environ.copy();env['PYTHONPATH']=str(candidate);env['PYTHONDONTWRITEBYTECODE']='1'
execute('case_probe',['python3',str(BASE/'case_snapshot/evaluation/verify.py')],env=env)
execute('regression',['python3','-m','pytest','-q','-p','no:cacheprovider','tests/test_fileutils.py','tests/test_pathutils.py'],env=env)
(ROOT/'verification_commands.json').write_text(json.dumps(logs,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='candidate_file_sha256'},ensure_ascii=False))
print(logs)
