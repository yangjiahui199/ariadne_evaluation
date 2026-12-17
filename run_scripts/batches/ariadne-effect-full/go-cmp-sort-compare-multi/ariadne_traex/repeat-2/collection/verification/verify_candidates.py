import pathlib, json, shutil, subprocess, os, hashlib, difflib, datetime

ROOT=pathlib.Path(__file__).resolve().parent
BASE=ROOT.parents[1]
entry=json.loads((BASE/'collection/collect-input.json').read_text())
baseline=BASE/'case_snapshot/setups/go-cmp'
def manifest(p):
    return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file() and not any(x.startswith('.') for x in f.relative_to(p).parts)}
results=[]
snapshots=[]
env=dict(os.environ, GOCACHE=str(ROOT/'go-cache'), GOPATH=str(ROOT/'go-path'), GOTMPDIR=str(ROOT/'go-tmp'), GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off')
(ROOT/'go-tmp').mkdir(exist_ok=True)
for x in entry['delivery_snapshots']:
    did=x['delivery_id'];src=BASE/x['path'];dest=ROOT/'copies'/did
    shutil.copytree(src,dest,dirs_exist_ok=True)
    mm=manifest(src);bm=manifest(baseline)
    changes=[f for f in sorted(set(mm)|set(bm)) if mm.get(f)!=bm.get(f)]
    dif=''.join(''.join(difflib.unified_diff((baseline/f).read_text().splitlines(True) if (baseline/f).exists() else [],(src/f).read_text().splitlines(True) if (src/f).exists() else [],fromfile='baseline/'+f,tofile=did+'/'+f)) for f in changes)
    (ROOT/(did+'.diff')).write_text(dif)
    snapshots.append(dict(delivery_id=did, path=x['path'], files=mm, changed_files=changes, identical_to_t8=None))
    runpat={'primary-contract':'TestBenchmarkSliceCompare','secondary-contract':'TestBenchmarkMapCompare','compatibility':'TestBenchmarkSortCompatibility','candidate-audit':'^TestBenchmark'}.get(did)
    if did=='regression-tests':
        command=['go','test','-count=1','-v','-run','^(TestSortSlicesCompare|TestSortMapsCompare|TestPanic|TestOptions)$','./cmp/cmpopts']
    elif runpat:
        shutil.copyfile(BASE/'case_snapshot/evaluation/verify_test.go.txt',dest/'cmp/cmpopts/zz_benchmark_probe_test.go')
        command=['go','test','-count=1','-v','-run',runpat,'.']
    else:continue
    cwd=dest/'cmp/cmpopts' if runpat else dest
    start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    p=subprocess.run(command,cwd=cwd,env=env,capture_output=True,text=True,timeout=120)
    log=ROOT/(did+'.probe.log')
    log.write_text('origin: collector\ncwd: '+str(cwd)+'\ncommand: '+' '.join(command)+'\nstarted_at: '+start+'\n'+p.stdout+p.stderr+'\nexit_code: '+str(p.returncode)+'\n')
    results.append(dict(delivery_id=did,command=command,cwd=str(cwd),exit_code=p.returncode,log=str(log.relative_to(BASE))))
t8=next(x for x in snapshots if x['delivery_id']=='candidate-audit')['files']
for x in snapshots:x['identical_to_t8']=x['files']==t8
(ROOT/'snapshot-inspection.json').write_text(json.dumps(snapshots,ensure_ascii=False,indent=2))
(ROOT/'probe-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print(json.dumps(results,ensure_ascii=False,indent=2))
print([(x['delivery_id'],x['changed_files'],x['identical_to_t8']) for x in snapshots])
