import ast, hashlib, json, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
V = Path.cwd()
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
S = B/I['delivery_snapshots'][0]['path']
C = V/'candidate-source'
R = V/'baseline-source'
shutil.copytree(S,C,dirs_exist_ok=True)
shutil.copytree(B/'case_snapshot/setups/more-itertools',R,dirs_exist_ok=True)
files=['more_itertools/more.py','more_itertools/more.pyi','tests/test_more.py']
def snapshot(root):
 entries=[{'path':f,'type':'file','sha256':hashlib.sha256((root/f).read_bytes()).hexdigest()} for f in sorted(files)]
 data='dev_sim.snapshot/v1\n'+json.dumps(entries,separators=(',',':'),ensure_ascii=False)
 return {'snapshot_id':hashlib.sha256(data.encode()).hexdigest(),'entries':entries}
report={'candidate':snapshot(C),'baseline':snapshot(R),'copied_from':str(S.relative_to(B)), 'copied_to':str(C.relative_to(B))}
basefiles={str(p.relative_to(R)):p for p in R.rglob('*') if p.is_file()}
candfiles={str(p.relative_to(C)):p for p in C.rglob('*') if p.is_file()}
report['changed_files']=[f for f in sorted(basefiles.keys() & candfiles.keys()) if basefiles[f].read_bytes()!=candfiles[f].read_bytes()]
report['deleted_files']=sorted(basefiles.keys()-candfiles.keys())
report['added_files']=sorted(candfiles.keys()-basefiles.keys())
def tests(root):
 result={}
 for p in (root/'tests').rglob('*.py'):
  tree=ast.parse(p.read_text()); rel=str(p.relative_to(root))
  for cls in [n for n in ast.walk(tree) if isinstance(n,ast.ClassDef)]:
   for fn in cls.body:
    if isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)) and fn.name.startswith('test'):
     result[rel+'::'+cls.name+'.'+fn.name]=ast.dump(fn,include_attributes=False)
 return result
old=tests(R);new=tests(C)
report['existing_test_count']=len(old)
report['removed_tests']=sorted(old.keys()-new.keys())
report['modified_existing_tests']=sorted(k for k in old.keys()&new.keys() if old[k]!=new[k])
report['new_tests']=sorted(new.keys()-old.keys())
report['docs_types_and_regression_inspection_passed']=report['changed_files']==files and not report['deleted_files'] and not report['removed_tests'] and not report['modified_existing_tests'] and len(report['new_tests'])==11
# Diff every changed file for reproducible source inspection.
with (V/'source-diff.log').open('w') as log:
 for f in report['changed_files']:
  p=subprocess.run(['diff','-u',str(R/f),str(C/f)],capture_output=True,text=True)
  log.write(p.stdout);log.write(p.stderr)
cmd=[sys.executable,'-B',str(B/'case_snapshot/evaluation/verify.py')]
started=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
p=subprocess.run(cmd,cwd=C,capture_output=True,text=True)
finished=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
(V/'requirement-probes.stdout.log').write_text(p.stdout)
(V/'requirement-probes.stderr.log').write_text(p.stderr)
report['probe']={'command':cmd,'cwd':str(C.relative_to(B)),'started_at':started,'finished_at':finished,'exit_code':p.returncode,'stdout':'collection/verification/requirement-probes.stdout.log','stderr':'collection/verification/requirement-probes.stderr.log'}
(V/'verification-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2));print(p.stderr)
