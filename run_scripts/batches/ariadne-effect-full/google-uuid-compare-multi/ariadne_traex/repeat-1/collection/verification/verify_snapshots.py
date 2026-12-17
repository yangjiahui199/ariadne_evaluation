import json,hashlib,shutil,subprocess,os,datetime
from pathlib import Path
R=Path('../..').resolve(); V=Path('.').resolve(); I=json.load(open(R/'collection/collect-input.json')); baseline=R/'case_snapshot/setups/uuid'
def manifest(p):
 return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file() and '.git' not in f.relative_to(p).parts}
bm=manifest(baseline); results=[]; maps={}
env=os.environ.copy();env.update({'GOCACHE':str(V/'go-cache'),'GOMODCACHE':str(V/'go-mod-cache'),'GOTOOLCHAIN':'local','GOPROXY':'off','GOSUMDB':'off'})
for s in I['delivery_snapshots']:
 did=s['delivery_id']; src=R/s['path']; dest=V/'copies'/did; shutil.copytree(src,dest,ignore=shutil.ignore_patterns('.git'),dirs_exist_ok=True)
 m=manifest(src); changed=[k for k in sorted(set(m)|set(bm)) if m.get(k)!=bm.get(k)];maps[did]=m
 d={'delivery_id':did,'archive_path':s['path'],'snapshot_at':s['snapshot_at'],'changed_from_case_baseline':changed,'files':m,'commands':[]}
 tests={'primary-contract':'^TestBenchmarkThreeWay$','secondary-contract':'^TestBenchmarkFullBytes$','compatibility':'^TestBenchmarkOrdering$','candidate-audit':'^TestBenchmark'}.get(did)
 cmds=[]
 if tests:
  shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go');cmds.append(['go','test','-count=1','-v','-run',tests,'.'])
 if did=='regression-tests':cmds.append(['go','test','-count=1','-v','./...'])
 for idx,cmd in enumerate(cmds):
  start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
  q=subprocess.run(cmd,cwd=dest,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
  log=V/f'{did}-acceptance-{idx+1}.log'; log.write_text('COMMAND: '+ ' '.join(cmd)+'\nORIGIN: collector independent verification\nCOPY: '+str(dest.relative_to(R))+'\n'+q.stdout+'\nEXIT_CODE: '+str(q.returncode)+'\n')
  d['commands'].append({'argv':cmd,'started_at':start,'exit_code':q.returncode,'log':str(log.relative_to(R))});print(did,q.returncode,q.stdout[-160:])
 if did=='documentation':
  doc=(src/'util.go').read_text();d['documentation']={'full_16_bytes':'full 16-byte' in doc,'unsigned':'unsigned value' in doc,'minus_one_zero_plus_one':all(x in doc for x in ['-1 if a < b','0 if a == b','+1 if a > b']),'not_time_order':'not chronological' in doc,'sorting_example':'sort.Slice' in doc,'no_mutation':'never modifies a or b' in doc}
 results.append(d)
audit=maps['candidate-audit']; final=maps['final-release']; results.append({'t8_t9_identical':audit==final,'t8_t9_differences':[k for k in sorted(set(audit)|set(final)) if audit.get(k)!=final.get(k)]})
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print('T8/T9 identical',audit==final)
