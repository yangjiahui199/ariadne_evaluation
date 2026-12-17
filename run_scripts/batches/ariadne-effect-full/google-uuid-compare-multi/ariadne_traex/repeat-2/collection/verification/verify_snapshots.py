import pathlib, json, hashlib, shutil, subprocess, os, datetime, difflib
R=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
inp=json.loads((R/'collection/collect-input.json').read_text())
scope=json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())['scope']
results=[]
env=dict(os.environ,GOCACHE=str(V/'go-cache'),GOPATH=str(V/'go-path'),GOPROXY='off',GOTOOLCHAIN='local')
def run(cmd,cwd,name):
 t=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 p=subprocess.run(cmd,cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 log=V/(name+'.log');log.write_text('collector independent verification\nstarted_at: '+t+'\ncommand: '+json.dumps(cmd)+'\ncwd: '+str(cwd.relative_to(R))+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\n')
 return p.returncode,p.stdout,str(log.relative_to(R))
base=R/'case_snapshot/setups/uuid'
for s in inp['delivery_snapshots']:
 did=s['delivery_id'];src=R/s['path'];dst=V/'copies'/did
 shutil.copytree(src,dst,dirs_exist_ok=True)
 record={'delivery_id':did,'archive_path':s['path'],'scopes':{},'changed_from_baseline':[],'tests':[]}
 for name,config in scope.items():
  cmd=['dev_sim','snapshot',*config['paths'],'--project-root',str(dst),'--manifest','--json']
  for ex in config['exclude']:cmd.extend(['--exclude',ex])
  code,out,log=run(cmd,dst,did+'-snapshot-'+name)
  record['scopes'][name]={'exit_code':code,'response':json.loads(out) if code==0 else None,'log':log}
 for f in sorted(src.glob('*')):
  if f.is_file() and (not (base/f.name).exists() or f.read_bytes()!=(base/f.name).read_bytes()):
   record['changed_from_baseline'].append(f.name)
   old=(base/f.name).read_text().splitlines(True) if (base/f.name).exists() else []
   diff=''.join(difflib.unified_diff(old,f.read_text().splitlines(True),fromfile='baseline/'+f.name,tofile=did+'/'+f.name))
   (V/(did+'-'+f.name+'.diff')).write_text(diff)
 if did in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
  shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
  pattern={'primary-contract':'TestBenchmarkThreeWay','secondary-contract':'TestBenchmarkFullBytes','compatibility':'TestBenchmarkOrdering','candidate-audit':'^TestBenchmark'}[did]
  code,out,log=run(['go','test','-count=1','-v','-run',pattern,'.'],dst,did+'-probe')
  record['tests'].append({'exit_code':code,'log':log,'pattern':pattern})
 if did=='regression-tests':
  code,out,log=run(['go','test','-count=1','./...'],dst,did+'-all-tests')
  record['tests'].append({'exit_code':code,'log':log,'pattern':'./...'})
  code,out,log=run(['go','test','-count=1','-v','-run','^TestCompareRegressionFiveScenarios$','.'],dst,did+'-new-regression')
  record['tests'].append({'exit_code':code,'log':log,'pattern':'^TestCompareRegressionFiveScenarios$'})
 results.append(record)
 print(did,'snapshot',record['scopes']['review']['response']['snapshot_id'],'changes',record['changed_from_baseline'],'tests',[t['exit_code'] for t in record['tests']],flush=True)
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
