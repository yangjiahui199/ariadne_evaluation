import pathlib,json,hashlib,shutil,subprocess,os,datetime
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();inp=json.load(open(R/'collection/collect-input.json'))
probe=R/'case_snapshot/evaluation/verify_test.go.txt';baseline=R/'case_snapshot/setups/go-cmp'
def manifest(root):return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
base=manifest(baseline);results=[]
env=os.environ.copy();env.update(GOCACHE=str(V/'go-cache'),GOTMPDIR=str(V/'go-tmp'),GOTOOLCHAIN='local',GOENV='off');(V/'go-tmp').mkdir(exist_ok=True)
patterns={'primary-contract':'TestBenchmarkSliceCompare','secondary-contract':'TestBenchmarkMapCompare','compatibility':'TestBenchmarkSortCompatibility','regression-tests':None,'documentation':None,'candidate-audit':'^TestBenchmark','final-release':None}
for snap in inp['delivery_snapshots']:
 did=snap['delivery_id'];src=R/snap['path'];dst=V/'copies'/did;shutil.copytree(src,dst,dirs_exist_ok=True)
 m=manifest(src);diff={'changed':[f for f in m if f in base and m[f]!=base[f]],'added':[f for f in m if f not in base],'removed':[f for f in base if f not in m]}
 rec=dict(delivery_id=did,original_path=snap['path'],manifest=m,baseline_diff=diff,tests=[])
 n={'primary-contract':1,'secondary-contract':2,'compatibility':3,'regression-tests':4,'documentation':5,'candidate-audit':6,'final-release':7}[did]
 rp=R/f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/review-manifest.json'
 if rp.exists():
  rm=json.load(open(rp));rec['runtime_review_snapshot']=rm['snapshot_id'];rec['runtime_manifest_mismatches']=[f['path'] for f in rm['manifest'] if m.get(f['path'])!=f['sha256']];rec['runtime_manifest_extra']=list(set(m)-set(f['path'] for f in rm['manifest']))
 cmds=[]
 if did=='regression-tests':cmds=[(['go','test','-count=1','-v','./...'],dst,'regression-all')]
 elif patterns[did]:
  shutil.copyfile(probe,dst/'cmp/cmpopts/zz_benchmark_probe_test.go');cmds=[(['go','test','-count=1','-v','-run',patterns[did],'.'],dst/'cmp/cmpopts','probe')]
 for cmd,cwd,label in cmds:
  log=V/f'{did}-{label}.log';t0=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
  with log.open('w') as out:
   out.write('collector independent verification\ncommand: '+json.dumps(cmd)+'\ncwd: '+str(cwd)+'\nstarted_at: '+t0+'\n');out.flush();run=subprocess.run(cmd,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
   t1=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z');out.write(f'\nfinished_at: {t1}\nexit_code: {run.returncode}\n')
  rec['tests'].append(dict(command=cmd,log=str(log.relative_to(R)),exit_code=run.returncode,started_at=t0,finished_at=t1));print(did,run.returncode,flush=True)
 results.append(rec)
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print('T8/T9 same complete source tree',results[-2]['manifest']==results[-1]['manifest'])
