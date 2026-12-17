import pathlib,json,hashlib,shutil,subprocess,datetime,difflib,os
V=pathlib.Path(__file__).resolve().parent;B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text());TS=json.loads((V/'parsed_tools.json').read_text())
results={};manifest={};orig=B/'case_snapshot/setups/uuid'
env=os.environ.copy();env.update(GOCACHE=str(V/'go-cache'),GOPATH=str(V/'go-path'),GOTMPDIR=str(V/'go-tmp'),GOTOOLCHAIN='local');(V/'go-tmp').mkdir(exist_ok=True)
for s in I['delivery_snapshots']:
 d=s['delivery_id'];src=B/s['path'];dst=V/'copies'/d
 shutil.copytree(src,dst,ignore=shutil.ignore_patterns('.git','.trae','.dev_sim_data'),dirs_exist_ok=True)
 files=sorted([p for p in src.glob('*.go')]+[src/'go.mod',src/'README.md'],key=lambda p:p.name)
 entries=[dict(path=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
 digest=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 changes=[]
 for p in files:
  old=orig/p.name
  if not old.exists() or old.read_bytes()!=p.read_bytes():changes.append(p.name)
 diff=''.join(''.join(difflib.unified_diff((orig/p.name).read_text().splitlines(True) if (orig/p.name).exists() else [],p.read_text().splitlines(True),fromfile='baseline/'+p.name,tofile=d+'/'+p.name)) for p in files if p.name in changes)
 (V/(d+'-source.diff')).write_text(diff)
 manifest[d]=dict(source_snapshot='collector-source-sha256:'+digest,entry_count=len(entries),entries=entries,changed_from_original=changes,snapshot_at=s['snapshot_at'])
 cmds=[]
 if d in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
  shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
  pattern={'primary-contract':'TestBenchmarkThreeWay','secondary-contract':'TestBenchmarkFullBytes','compatibility':'TestBenchmarkOrdering','candidate-audit':'^TestBenchmark'}[d]
  cmds.append(['go','test','-count=1','-v','-run',pattern,'.'])
 if d=='regression-tests':cmds.append(['go','test','-count=1','-v','./...'])
 if d=='documentation':cmds.append(['go','doc','.','Compare'])
 results[d]=[]
 for k,cmd in enumerate(cmds):
  start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
  p=subprocess.run(cmd,cwd=dst,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
  logfile=V/(d+('-'+str(k) if k else '')+'-verification.log')
  logfile.write_text('COMMAND: '+json.dumps(cmd)+'\nCWD: '+str(dst)+'\nCOLLECTOR_STARTED_AT: '+start+'\n'+p.stdout+'\nEXIT_CODE: '+str(p.returncode)+'\nCOLLECTOR_FINISHED_AT: '+end+'\n')
  results[d].append(dict(command=cmd,exit_code=p.returncode,log=str(logfile.relative_to(B)),started_at=start,finished_at=end))
  print(d,p.returncode,flush=True)
# Match archived candidates to the actual runtime manifest, not its label.
rt=next(json.loads(line) for t in TS if t['line']==405 for line in t['output'].splitlines() if line.startswith('{'))
for d in ['documentation','candidate-audit','final-release']:
 actual=[dict(path=e['path'],sha256=e['sha256']) for e in rt['manifest']]
 assert manifest[d]['entries']==actual, d
 manifest[d]['source_snapshot']=rt['snapshot_id'];manifest[d]['runtime_manifest_result_line']=411
assert manifest['candidate-audit']['entries']==manifest['final-release']['entries']
(V/'source_manifests.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));(V/'verification_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print('SOURCE_EQUALITY T8/T9 confirmed; changed files',manifest['candidate-audit']['changed_from_original'],flush=True)
