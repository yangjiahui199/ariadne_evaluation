import pathlib,shutil,subprocess,json,hashlib,ast,difflib,os
R=pathlib.Path('../..').resolve(); V=pathlib.Path.cwd(); inp=json.load(open('../collect-input.json')); results={}; manifests={};baseline=R/'case_snapshot/setups/tablib'; diff_report=[]
for s in inp['delivery_snapshots']:
 name=s['delivery_id'];src=R/s['path'];dst=V/'snapshots'/name
 shutil.copytree(src,dst,dirs_exist_ok=True)
 manifest={str(p.relative_to(src)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
 digest=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest();manifests[name]={'collector_scope_sha256':digest,'files':manifest,'original':s}
 diff=[]
 for p in sorted(src.rglob('*')):
  if p.is_file():
   rel=p.relative_to(src);b=baseline/rel
   if not b.is_file():diff.append({'path':str(rel),'status':'added'})
   elif b.read_bytes()!=p.read_bytes():
    diff.append({'path':str(rel),'status':'changed'})
    if str(rel) in ['src/tablib/core.py','tests/test_tablib.py','HISTORY.md']:
     diff_report += [f'\nDELIVERY {name} FILE {rel}\n']+list(difflib.unified_diff(b.read_text().splitlines(True),p.read_text().splitlines(True),fromfile='baseline/'+str(rel),tofile=name+'/'+str(rel)))
 for p in baseline.rglob('*'):
  if p.is_file() and not (src/p.relative_to(baseline)).exists():diff.append({'path':str(p.relative_to(baseline)),'status':'deleted'})
 tests={'primary-contract':['StackProbe.test_headerless'],'secondary-contract':['StackProbe.test_order_immutable'],'compatibility':['StackProbe.test_validation'],'candidate-audit':[]}
 results[name]={'diff':diff,'scope_sha256':digest}
 if name in tests:
  cmd=['python3','-B',str(R/'case_snapshot/evaluation/verify.py')]+tests[name]
  q=subprocess.run(cmd,cwd=dst,text=True,capture_output=True);log=V/(name+'-probe.log');log.write_text('CWD: '+str(dst)+'\nCOMMAND: '+json.dumps(cmd)+'\n'+q.stdout+q.stderr+'\nEXIT_CODE: '+str(q.returncode)+'\n')
  results[name].update(probe_exit_code=q.returncode,probe_log=str(log.relative_to(R)))
pathlib.Path('snapshot-manifests.json').write_text(json.dumps(manifests,indent=2));pathlib.Path('acceptance-results.json').write_text(json.dumps(results,indent=2));pathlib.Path('snapshot-diffs.log').write_text(''.join(diff_report))
print(json.dumps({k:{a:b for a,b in v.items() if a!='diff'} for k,v in results.items()},indent=2))
print('diff paths',{k:v['diff'] for k,v in results.items()})
