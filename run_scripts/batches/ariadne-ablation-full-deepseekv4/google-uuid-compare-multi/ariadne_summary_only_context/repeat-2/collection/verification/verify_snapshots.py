from evidence_lib import *
import hashlib, shutil, subprocess, os

baseline = json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())
basefiles = [x['path'] for x in baseline['manifest'] if not x['path'].startswith(('.ariadne/','.claude/','.codex/','.trae/','artifacts/'))]
results=[]
for s in INPUT['delivery_snapshots']:
    name=s['delivery_id']; src=R/s['path']; dest=V/'copies'/name
    dest.mkdir(parents=True,exist_ok=True)
    files=sorted(set(basefiles+[p.name for p in src.glob('*_test.go')]))
    manifest=[]
    for f in files:
        p=src/f
        if p.is_file():
            manifest.append({'path':f,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
            (dest/f).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest/f)
    sid='collector-source-sha256:'+hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    changes=[f for f in manifest if next((b.get('sha256') for b in baseline['manifest'] if b['path']==f['path']),None)!=f['sha256']]
    r={'delivery_id':name,'source_snapshot':sid,'snapshot_path':s['path'],'snapshot_at':s['snapshot_at'],'source_scope':files,'manifest':manifest,'changed_files_from_baseline':changes,'tests':[]}
    probe={'primary-contract':'TestBenchmarkThreeWay','secondary-contract':'TestBenchmarkFullBytes','compatibility':'TestBenchmarkOrdering','candidate-audit':'^TestBenchmark'}.get(name)
    commands=[]
    if probe:
        shutil.copy2(R/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
        commands=[['go','test','-count=1','-v','-run',probe,'.']]
    elif name=='regression-tests':
        commands=[['go','test','-count=1','-v','./...']]
    for j,cmd in enumerate(commands):
        env=dict(os.environ,GOCACHE=str(V/'go-cache'),GOPATH=str(V/'go-path'),GOTOOLCHAIN='local')
        begin=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        p=subprocess.run(cmd,cwd=dest,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        log=V/'logs'/f'{name}-{j+1}.log';log.parent.mkdir(exist_ok=True)
        log.write_text('COMMAND: '+' '.join(cmd)+'\nCWD: '+str(dest)+'\nSTARTED: '+begin+'\n'+p.stdout+'\nEXIT_CODE: '+str(p.returncode)+'\n')
        r['tests'].append({'command':cmd,'exit_code':p.returncode,'log':str(log.relative_to(R)),'log_lines':len(log.read_text().splitlines())})
    if name=='documentation':
        r['documentation']=(src/'README.md').read_text()
    results.append(r)
dump('snapshot-inspection.json',results)
for r in results: print(r['delivery_id'],r['source_snapshot'],[c['path'] for c in r['changed_files_from_baseline']],[(t['command'],t['exit_code']) for t in r['tests']])
