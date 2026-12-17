import json, pathlib, shutil, hashlib, difflib, subprocess, datetime, os
from concurrent.futures import ThreadPoolExecutor

BASE=pathlib.Path(__file__).resolve().parents[2]
OUT=pathlib.Path(__file__).resolve().parent
inp=json.load(open(BASE/'collection/collect-input.json'))
exclude={'.git','.trae','.dev_sim_data','artifacts','.cache','node_modules'}
def files(root, scope=False):
    result={}
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if p.is_file() and not any(x in exclude for x in rel.parts):
            if not scope or rel.as_posix()=='go.mod' or rel.parts[0]=='cmp':
                result[rel.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result
baseline=BASE/'case_snapshot/setups/go-cmp'
baseline_files=files(baseline)
audits=[]
for snap in inp['delivery_snapshots']:
    name=snap['delivery_id'];root=BASE/snap['path'];copy=OUT/'copies'/name
    if not copy.exists():shutil.copytree(root,copy,ignore=lambda d,n:[x for x in n if x in exclude])
    original=files(root);copied=files(copy);assert original==copied
    scope=files(root,True)
    digest=hashlib.sha256(json.dumps(scope,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    changed=[p for p in sorted(set(original)|set(baseline_files)) if original.get(p)!=baseline_files.get(p)]
    before_name=audits[-1]['delivery_id'] if audits else None
    before=BASE/inp['delivery_snapshots'][len(audits)-1]['path'] if audits else baseline
    previous=files(before)
    incremental=[p for p in sorted(set(original)|set(previous)) if original.get(p)!=previous.get(p)]
    audit=dict(delivery_id=name,archive_path=snap['path'],copy_path=str(copy.relative_to(BASE)),snapshot_at=snap['snapshot_at'],scope=['go.mod','cmp'],scope_manifest=scope,collector_source_fingerprint='collector-sha256:'+digest,copy_matches_archive=True,changed_from_baseline=changed,previous_delivery_id=before_name,changed_from_previous=incremental)
    diff=''
    for p in incremental:
        old=(before/p).read_text().splitlines(True) if (before/p).exists() else []
        new=(root/p).read_text().splitlines(True) if (root/p).exists() else []
        diff+=''.join(difflib.unified_diff(old,new,fromfile='previous/'+p,tofile=name+'/'+p))
    (OUT/(name+'.diff')).write_text(diff)
    audits.append(audit)
(OUT/'snapshot-audit.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2)+'\n')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def run(name,args,relative):
    cwd=OUT/'copies'/name/relative
    env=os.environ.copy();env.update(GOCACHE=str(OUT/'go-cache'),GOTMPDIR=str(OUT/'go-tmp'),GOTOOLCHAIN='local',GOPROXY='off',GOSUMDB='off')
    for key in ['GOCACHE','GOTMPDIR']:pathlib.Path(env[key]).mkdir(exist_ok=True)
    record=dict(delivery_id=name,command=args,cwd=str(cwd.relative_to(BASE)),origin='collector',started_at=now())
    proc=subprocess.run(args,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    record.update(finished_at=now(),exit_code=proc.returncode)
    prefix=OUT/(name+'-acceptance')
    prefix.with_suffix('.stdout').write_text(proc.stdout);prefix.with_suffix('.stderr').write_text(proc.stderr)
    prefix.with_suffix('.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
    print(name,proc.returncode,flush=True)
    return record
jobs=[]
for name,pattern in [('primary-contract','TestBenchmarkSliceCompare'),('secondary-contract','TestBenchmarkMapCompare'),('compatibility','TestBenchmarkSortCompatibility'),('candidate-audit','^TestBenchmark')]:
    dst=OUT/'copies'/name/'cmp/cmpopts/zz_benchmark_probe_test.go'
    shutil.copyfile(BASE/'case_snapshot/evaluation/verify_test.go.txt',dst)
    jobs.append((name,['go','test','-count=1','-v','-run',pattern,'.'],'cmp/cmpopts'))
jobs.append(('regression-tests',['go','test','-count=1','-json','./...'],'.'))
with ThreadPoolExecutor(max_workers=5) as pool:
    results=list(pool.map(lambda j:run(*j),jobs))
(OUT/'acceptance-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
