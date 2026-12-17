import json,pathlib,shutil,subprocess,os,hashlib,datetime
from evidence_helpers import BASE,HERE,INPUT
logs=HERE/'checks';logs.mkdir(exist_ok=True)
results={}
probe=BASE/'case_snapshot/evaluation/verify_test.go.txt'
base=BASE/'case_snapshot/setups/go-cmp'
def manifest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and '.git' not in p.parts}
bm=manifest(base)
for ss in INPUT['delivery_snapshots']:
    did=ss['delivery_id'];src=BASE/ss['path'];dst=HERE/'copies'/did
    if dst.exists():raise RuntimeError('Refuse to overwrite existing copy '+str(dst))
    shutil.copytree(src,dst)
    m=manifest(src);changed=sorted(k for k in bm.keys()|m.keys() if bm.get(k)!=m.get(k))
    full=hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    info={'archive':ss['path'],'files':m,'full_source_sha256':full,'changes_from_case_baseline':changed,'commands':[]}
    commands=[]
    pattern={'primary-contract':'TestBenchmarkSliceCompare','secondary-contract':'TestBenchmarkMapCompare','compatibility':'TestBenchmarkSortCompatibility','candidate-audit':'^TestBenchmark'}.get(did)
    if pattern:
        shutil.copyfile(probe,dst/'cmp/cmpopts/zz_benchmark_probe_test.go')
        commands.append((['go','test','-count=1','-v','-run',pattern,'.'],dst/'cmp/cmpopts','probe'))
    if did=='regression-tests':commands.append((['go','test','-count=1','-json','./...'],dst,'discovery'))
    for cmd,cwd,label in commands:
        env=os.environ.copy();env['GOCACHE']=str(HERE/'go-cache');env['GOMODCACHE']=str(HERE/'go-mod-cache');env['GOPROXY']='off';env['GOTOOLCHAIN']='local'
        started=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        result=subprocess.run(cmd,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        log=logs/f'{did}-{label}.log';log.write_text(result.stdout)
        info['commands'].append(dict(argv=cmd,cwd=str(cwd),exit_code=result.returncode,started_at=started,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),log=str(log.relative_to(BASE))))
        print(did,label,result.returncode,flush=True)
    results[did]=info
(logs/'snapshot-inspection.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
