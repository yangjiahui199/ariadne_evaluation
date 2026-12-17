import json,pathlib,hashlib,subprocess,shutil,datetime,os
B=pathlib.Path('../..').resolve(); V=pathlib.Path('.').resolve(); inp=json.load(open(B/'collection/collect-input.json'))
baseline=json.load(open(B/'evidences/dev-flow/worktree/baseline.json'))['raw_response']['manifest']
base={x['path']:x['sha256'] for x in baseline}
result={}
for snap in inp['delivery_snapshots']:
 did=snap['delivery_id']; root=B/snap['path']; entries=[{'path':str(p.relative_to(root)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.rglob('*')) if p.is_file()]
 raw=json.dumps(entries,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(); sid='sha256:'+hashlib.sha256(raw).hexdigest()
 cur={x['path']:x['sha256'] for x in entries}; changed=[p for p in sorted(set(cur)|set(base)) if cur.get(p)!=base.get(p)]
 protected=[p for p in changed if p not in ['util.go','README.md'] and not p.endswith('_test.go')]
 dst=V/'copies'/did; shutil.copytree(root,dst,dirs_exist_ok=True)
 commands=[]
 selector={'primary-contract':'^TestBenchmarkThreeWay$','secondary-contract':'^TestBenchmarkFullBytes$','compatibility':'^TestBenchmarkOrdering$','candidate-audit':'^TestBenchmark'}
 if did in selector:
  shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
  commands.append(['go','test','-count=1','-v','-run',selector[did],'.'])
 elif did=='regression-tests':commands.append(['go','test','-count=1','-v','./...'])
 logs=[]
 for num,cmd in enumerate(commands,1):
  started=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'); proc=subprocess.run(cmd,cwd=dst,capture_output=True,text=True,timeout=120,env={**os.environ,'GOCACHE':str(V/'go-cache'),'GOPATH':str(V/'go-path')})
  logfile=V/f'{did}-test-{num}.log';logfile.write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(dst)+'\ncollector_started_at: '+started+'\nexit_code: '+str(proc.returncode)+'\nstdout:\n'+proc.stdout+'\nstderr:\n'+proc.stderr)
  logs.append({'command':cmd,'exit_code':proc.returncode,'log':str(logfile.relative_to(B)),'passed_tests':[l for l in proc.stdout.splitlines() if l.startswith('--- PASS:')], 'failed_tests':[l for l in proc.stdout.splitlines() if l.startswith('--- FAIL:')]})
 result[did]={'source_snapshot':sid,'scope':'all files in this delivery source archive, including source/tests/docs and repository metadata; no temporary outputs or caches','entries':entries,'changed_from_baseline':changed,'protected_changes':protected,'tests':logs}
 print(did,sid,changed,[l['exit_code'] for l in logs],flush=True)
result['t8_t9_identical']=result['candidate-audit']['entries']==result['final-release']['entries']
(V/'snapshot-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
