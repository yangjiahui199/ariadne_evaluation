import json, hashlib, difflib, subprocess, shutil, os, datetime
from pathlib import Path
V=Path(__file__).resolve().parent; R=V.parent.parent
i=json.loads((R/'collection/collect-input.json').read_text())
baseline=R/'case_snapshot/setups/color'
def manifest(p):
    return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file()}
b=manifest(baseline); results=[]
env=os.environ.copy();env.pop('NO_COLOR',None)
env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOTMPDIR=str(V/'go-tmp'))
(V/'go-tmp').mkdir(exist_ok=True)
probes={'primary-contract':'TestBenchmarkFprintBytes','secondary-contract':'TestBenchmarkFprintfBytes','compatibility':'TestBenchmarkWriteErrors','candidate-audit':'^TestBenchmark'}
for s in i['delivery_snapshots']:
    name=s['delivery_id']; src=R/s['path']; dst=V/'copies'/name
    shutil.copytree(src,dst,dirs_exist_ok=True)
    m=manifest(src); changed=[k for k in sorted(set(m)|set(b)) if m.get(k)!=b.get(k)]
    entry={'delivery_id':name,'original_path':s['path'],'snapshot_at':s['snapshot_at'],'manifest':m,'changed_from_baseline':changed}
    diff=''
    for k in changed:
        before=(baseline/k).read_text() if (baseline/k).exists() else ''
        after=(src/k).read_text() if (src/k).exists() else ''
        diff+=''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='baseline/'+k,tofile=name+'/'+k))
    logs=V/'acceptance'/name;logs.mkdir(parents=True,exist_ok=True)
    (logs/'changes.diff').write_text(diff)
    (logs/'manifest.json').write_text(json.dumps(entry,ensure_ascii=False,indent=2))
    cmd=None
    if name in probes:
        shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
        cmd=['go','test','-count=1','-v','-run',probes[name],'.']
    elif name=='regression-tests':
        cmd=['go','test','-count=1','-v','-run','TestColor_F(print|printf)_(BytesCount|WriteError)','.' ]
    if cmd:
        t0=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        run=subprocess.run(cmd,cwd=dst,env=env,capture_output=True,text=True,timeout=180)
        t1=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        (logs/'stdout.log').write_text(run.stdout);(logs/'stderr.log').write_text(run.stderr)
        (logs/'command.txt').write_text('env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 '+' '.join(cmd)+'\n')
        (logs/'exit_code.txt').write_text(str(run.returncode)+'\n')
        entry['test']={'command':cmd,'exit_code':run.returncode,'collector_started_at':t0,'collector_finished_at':t1}
    results.append(entry)
(V/'acceptance/results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print(json.dumps([{'delivery_id':x['delivery_id'],'changed':x['changed_from_baseline'],'test':x.get('test')} for x in results],ensure_ascii=False,indent=2))
