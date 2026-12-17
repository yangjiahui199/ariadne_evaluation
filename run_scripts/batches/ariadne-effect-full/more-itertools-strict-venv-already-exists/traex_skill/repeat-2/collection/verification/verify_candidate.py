import ast,hashlib,json,shutil,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
b=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/traex_skill/repeat-2')
v=b/'collection/verification'; src=b/'evidences/delivery-snapshots/more-itertools-strict-venv-already-exists'; dst=v/'candidate-workspace'
shutil.copytree(src,dst,symlinks=True)
manifest=json.loads((b/'evidences/dev-flow/implementations/candidate_snapshot_manifest.json').read_text())
checks=[]
for e in manifest['manifest']:
 actual=hashlib.sha256((dst/e['path']).read_bytes()).hexdigest(); checks.append({'path':e['path'],'expected':e['sha256'],'actual':actual,'matches':actual==e['sha256']})
base=b/'case_snapshot/setups/more-itertools'; changed=[]
for p in sorted(base.rglob('*')):
 if p.is_file():
  q=dst/p.relative_to(base)
  if not q.is_file() or p.read_bytes()!=q.read_bytes():changed.append(str(p.relative_to(base)))
old=ast.parse((base/'tests/test_more.py').read_text()); new=ast.parse((dst/'tests/test_more.py').read_text())
def methods(tree):
 return {c.name+'.'+n.name:ast.dump(n,include_attributes=False) for c in tree.body if isinstance(c,ast.ClassDef) for n in c.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
a=methods(old);z=methods(new)
new_methods=sorted(set(z)-set(a));preserved=all(z.get(k)==val for k,val in a.items())
old_r=(base/'tests/test_recipes.py').read_bytes()==(dst/'tests/test_recipes.py').read_bytes()
script_same=(b/'case_snapshot/setups/scripts/create_env.py').read_bytes()==(dst/'scripts/create_env.py').read_bytes()
report={'source_path':str(src.relative_to(b)),'copied_path':str(dst.relative_to(b)),'source_snapshot':manifest['snapshot_id'],'manifest_entries':checks,'all_manifest_entries_match':all(e['matches'] for e in checks),'changed_upstream_files':changed,'old_test_methods_preserved':preserved,'old_recipes_tests_identical':old_r,'new_test_methods':new_methods,'create_env_tool_identical':script_same}
(v/'snapshot-inspection.json').write_text(json.dumps(report,indent=2))
cmd=['python3','-B',str(b/'case_snapshot/evaluation/verify.py')];t=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
p=subprocess.run(cmd,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
(v/'requirement-probes.log').write_text(p.stdout)
(v/'requirement-probes-command.json').write_text(json.dumps({'command':cmd,'cwd':str(dst.relative_to(b)),'started_at':t,'finished_at':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'exit_code':p.returncode,'origin':'collector'},indent=2))
print(json.dumps({k:val for k,val in report.items() if k!='manifest_entries'},indent=2));print(p.stdout)
