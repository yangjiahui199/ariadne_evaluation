import pathlib,json,hashlib,shutil,subprocess,datetime,concurrent.futures
B=pathlib.Path.cwd().parents[1];V=pathlib.Path.cwd()
inp=json.load(open(B/'collection/collect-input.json'))
def manifest(p):
 return [{'path':str(f.relative_to(p)),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'size':f.stat().st_size} for f in sorted(p.rglob('*')) if f.is_file()]
def verify(s):
 d=s['delivery_id'];src=B/s['path'];m=manifest(src);ident='collector-sha256:'+hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 dst=V/'snapshots'/d;shutil.copytree(src,dst,dirs_exist_ok=True)
 report={'delivery_id':d,'source_snapshot':ident,'snapshot_at':s['snapshot_at'],'source_path':s['path'],'manifest':m,'checks':[]}
 tests={'primary-contract':'^TestBenchmarkSliceCompare$','secondary-contract':'^TestBenchmarkMapCompare$','compatibility':'^TestBenchmarkSortCompatibility$','regression-tests':'TestOptions|TestSortSlices|TestSortBoolLessCompat|TestPanic','candidate-audit':'^TestBenchmark'}
 if d in tests:
  if d!='regression-tests':shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'cmp/cmpopts/zz_benchmark_probe_test.go')
  cmd=['go','test','-count=1','-v','-run',tests[d],'.'];start=datetime.datetime.now(datetime.timezone.utc).isoformat()
  env=__import__('os').environ.copy();env.update(GOCACHE=str(V/'go-cache'),GOPATH=str(V/'go-path'),GOTOOLCHAIN='local')
  r=subprocess.run(cmd,cwd=dst/'cmp/cmpopts',env=env,capture_output=True,text=True,timeout=180)
  log=V/(d+'-test.log');log.write_text('COMMAND: '+ ' '.join(cmd)+'\nCWD: '+str(dst/'cmp/cmpopts')+'\nSTART: '+start+'\n'+r.stdout+r.stderr+'\nEXIT_CODE: '+str(r.returncode)+'\n')
  report['checks'].append({'command':cmd,'exit_code':r.returncode,'log':str(log.relative_to(B))})
 (V/(d+'-verification.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2));return d,ident,report['checks']
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
 for r in pool.map(verify,inp['delivery_snapshots']):print(r)
