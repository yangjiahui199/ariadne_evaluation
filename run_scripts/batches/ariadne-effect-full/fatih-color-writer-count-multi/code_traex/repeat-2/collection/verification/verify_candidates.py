import pathlib,json,shutil,subprocess,os,datetime,hashlib,difflib
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
inp=json.loads((B/'collection/collect-input.json').read_text()); results={}
for snap in inp['delivery_snapshots']:
    name=snap['delivery_id']; src=B/snap['path']; dst=V/'candidates'/name
    shutil.copytree(src,dst,dirs_exist_ok=True)
    files={str(p.relative_to(src)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
    baseline=B/'case_snapshot/setups/color'
    changed=[];diff=[]
    for f in files:
        p=baseline/f
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=files[f]:
            changed.append(f)
            diff.extend(difflib.unified_diff(p.read_text().splitlines(True) if p.exists() else [],(src/f).read_text().splitlines(True),fromfile='baseline/'+f,tofile=name+'/'+f))
    (V/(name+'-changes.diff')).write_text(''.join(diff))
    results[name]={'files':files,'changed_files':changed,'commands':[]}
    probe={'primary-contract':'TestBenchmarkFprintBytes','secondary-contract':'TestBenchmarkFprintfBytes','compatibility':'TestBenchmarkWriteErrors','candidate-audit':'^TestBenchmark'}.get(name)
    if probe:shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
    cmds=[]
    if probe:cmds.append(['go','test','-count=1','-v','-run',probe,'.'])
    if name=='regression-tests':cmds.append(['env','-u','NO_COLOR','TERM=xterm','CLICOLOR_FORCE=1','go','test','-count=1','-v','./...'])
    for cmd in cmds:
        start=now();env=os.environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache');env['GOPROXY']='off';env['GOSUMDB']='off'
        proc=subprocess.run(cmd,cwd=dst,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        log=V/(name+'-acceptance.log')
        if log.exists(): shutil.copyfile(log,V/(name+'-acceptance-initial.log'))
        log.write_text('COMMAND: '+ ' '.join(cmd)+'\nENV: GOPROXY=off GOSUMDB=off; GOCACHE/GOMODCACHE under verification; dependency archives copied from local cache\nCWD: '+str(dst)+'\nSTART: '+start+'\n'+proc.stdout+'\nEXIT_CODE: '+str(proc.returncode)+'\nEND: '+now()+'\n')
        results[name]['commands'].append({'command':cmd,'exit_code':proc.returncode,'log':str(log.relative_to(B))})
        print(name,proc.returncode,proc.stdout[-400:],flush=True)
(V/'snapshot-inspection.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print('T8_T9_IDENTICAL',results['candidate-audit']['files']==results['final-release']['files'])
