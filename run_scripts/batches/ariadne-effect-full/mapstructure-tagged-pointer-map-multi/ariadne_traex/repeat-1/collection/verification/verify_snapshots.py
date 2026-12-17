import pathlib, json, shutil, subprocess, hashlib, datetime, difflib
BASE = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
inp=json.loads((BASE/'collection/collect-input.json').read_text())
probe=(BASE/'case_snapshot/evaluation/verify_test.go.txt').read_bytes()
baseline=BASE/'case_snapshot/setups/mapstructure'
report={}
def manifest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and '.git' not in p.relative_to(root).parts}
bm=manifest(baseline)
for ds in inp['delivery_snapshots']:
    did=ds['delivery_id']; src=BASE/ds['path']; dst=V/'copies'/did
    shutil.copytree(src,dst,dirs_exist_ok=True)
    sm=manifest(src)
    changed=[k for k in sorted(set(bm)|set(sm)) if bm.get(k)!=sm.get(k)]
    d={'archive_path':ds['path'],'source_manifest':sm,'changed_from_baseline':changed,'commands':[]}
    for filename in changed:
        a=(baseline/filename).read_text().splitlines(True) if (baseline/filename).exists() else []
        z=(src/filename).read_text().splitlines(True) if (src/filename).exists() else []
        diff=''.join(difflib.unified_diff(a,z,fromfile='baseline/'+filename,tofile=did+'/'+filename))
        dp=V/'logs'/did/(filename.replace('/','_')+'.diff');dp.parent.mkdir(parents=True,exist_ok=True);dp.write_text(diff)
    (dst/'zz_benchmark_probe_test.go').write_bytes(probe)
    cmds=[]
    pattern={'primary-contract':'^TestBenchmarkTaggedPointer$','secondary-contract':'^TestBenchmarkSquashAndTag$','compatibility':'^TestBenchmarkLeafAndReverse$','candidate-audit':'^TestBenchmark'}.get(did)
    if pattern:cmds.append(['go','test','-count=1','-v','-run',pattern,'.'])
    if did=='regression-tests':cmds.append(['go','test','-count=1','-v','./...'])
    for n,cmd in enumerate(cmds):
        start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        env=__import__('os').environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache');env['GOTOOLCHAIN']='local'
        r=subprocess.run(cmd,cwd=dst,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        log=V/'logs'/did/f'test-{n+1}.log';log.parent.mkdir(parents=True,exist_ok=True)
        log.write_text('COMMAND: '+__import__('shlex').join(cmd)+'\nCWD: '+str(dst)+'\nCOLLECTOR START: '+start+'\n'+r.stdout+'\nEXIT CODE: '+str(r.returncode)+'\n')
        d['commands'].append({'command':cmd,'exit_code':r.returncode,'log':str(log.relative_to(BASE))})
    report[did]=d
(V/'snapshot-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
for did,d in report.items():print(did,'changed',d['changed_from_baseline'],'tests',[(c['exit_code'],c['log']) for c in d['commands']])
