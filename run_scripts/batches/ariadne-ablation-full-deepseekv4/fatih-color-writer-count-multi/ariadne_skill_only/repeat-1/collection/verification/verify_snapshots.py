import json, hashlib, shutil, subprocess, os, difflib
from pathlib import Path
V=Path(__file__).resolve().parent
B=V.parent.parent
entry=json.loads((B/'collection/collect-input.json').read_text())
baseline=B/'case_snapshot/setups/color'
results={}
for snap in entry['delivery_snapshots']:
    did=snap['delivery_id']; src=B/snap['path']; dst=V/'copies'/did
    if not dst.exists(): shutil.copytree(src,dst)
    files={str(p.relative_to(src)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
    tree=hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    changed=[]; diff=[]
    for name in sorted(set(files)|{str(p.relative_to(baseline)) for p in baseline.rglob('*') if p.is_file()}):
        old=(baseline/name).read_text() if (baseline/name).exists() else ''
        new=(src/name).read_text() if (src/name).exists() else ''
        if old!=new:
            changed.append(name)
            diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='baseline/'+name,tofile=did+'/'+name))
    (V/(did+'.diff')).write_text(''.join(diff))
    results[did]={'files':files,'source_tree_sha256':tree,'changed_from_baseline':changed,'snapshot_at':snap['snapshot_at'],'commands':[]}
    probes={'primary-contract':'^TestBenchmarkFprintBytes$','secondary-contract':'^TestBenchmarkFprintfBytes$','compatibility':'^TestBenchmarkWriteErrors$','candidate-audit':'^TestBenchmark'}
    commands=[]
    if did in probes:
        shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
        commands.append(['go','test','-count=1','-v','-run',probes[did],'.'])
    if did=='regression-tests':commands.append(['go','test','-count=1','-v','-run','TestFprintByteCount|TestFprintfByteCount|TestFprintWriteError|TestFprintfWriteError','.'])
    for j,cmd in enumerate(commands):
        env=os.environ.copy();env.pop('NO_COLOR',None);env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOPROXY='off')
        r=subprocess.run(cmd,cwd=dst,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        log=V/(did+f'.probe-{j}.log')
        log.write_text('cwd='+str(dst)+'\ncommand='+json.dumps(cmd)+'\nenv: NO_COLOR unset; TERM=xterm; CLICOLOR_FORCE=1\n'+r.stdout+'\nexit_code='+str(r.returncode)+'\n')
        results[did]['commands'].append({'argv':cmd,'exit_code':r.returncode,'log':str(log.relative_to(B))})
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:{'changed':v['changed_from_baseline'],'tree':v['source_tree_sha256'],'exit_codes':[x['exit_code'] for x in v['commands']]} for k,v in results.items()},indent=2))
