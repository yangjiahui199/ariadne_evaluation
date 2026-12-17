import json, hashlib, shutil, subprocess, os, difflib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
R = {'algorithm':'sha256 of canonical JSON list of {path,sha256}; all archived source/test/documentation files, excluding generated artifacts', 'snapshots':{}, 'tests':{}}
def manifest(p):
    return [{'path':str(f.relative_to(p)), 'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(p.rglob('*')) if f.is_file()]
def identity(m):
    return 'source-sha256-'+hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
baseline=B/'case_snapshot/setups/color'
bm=manifest(baseline)
R['baseline']={'manifest':bm,'source_snapshot':identity(bm)}
env=os.environ.copy();env.pop('NO_COLOR',None);env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'),GOTMPDIR=str(V/'go-tmp'))
(V/'go-tmp').mkdir(exist_ok=True)
def run(did,cwd,argv,name):
    log=V/(did+'-'+name+'.log')
    start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    result=subprocess.run(argv,cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    log.write_text('collector independent verification\ncommand: '+json.dumps(argv)+'\nstarted_at: '+start+'\n'+result.stdout+'\nexit_code: '+str(result.returncode)+'\nfinished_at: '+end+'\n')
    return {'command':argv,'exit_code':result.returncode,'log':str(log.relative_to(B)),'started_at':start,'finished_at':end}
for snap in I['delivery_snapshots']:
    did=snap['delivery_id'];p=B/snap['path'];m=manifest(p);canonical=identity(m)
    expected={x['path']:x['sha256'] for x in bm};actual={x['path']:x['sha256'] for x in m}
    changed=[x for x in sorted(set(expected)|set(actual)) if expected.get(x)!=actual.get(x)]
    R['snapshots'][did]={'source_snapshot':canonical,'snapshot_at':snap['snapshot_at'],'manifest':m,'changed_from_baseline':changed,'archive_path':snap['path']}
    cp=V/'snapshots'/did
    if not cp.exists():shutil.copytree(p,cp)
    for name in ['color.go','color_test.go','README.md','go.mod','go.sum']:
        diff=''.join(difflib.unified_diff((baseline/name).read_text().splitlines(True),(p/name).read_text().splitlines(True),fromfile='baseline/'+name,tofile=did+'/'+name))
        (V/(did+'-'+name+'.diff')).write_text(diff or '(no changes)\n')
    if did in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
        shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',cp/'zz_benchmark_probe_test.go')
        probe={'primary-contract':'^TestBenchmarkFprintBytes$','secondary-contract':'^TestBenchmarkFprintfBytes$','compatibility':'^TestBenchmarkWriteErrors$','candidate-audit':'^TestBenchmark'}[did]
        R['tests'][did]=run(did,cp,['go','test','-count=1','-v','-run',probe,'.'],'probe')
    if did=='regression-tests':
        R['tests'][did]=run(did,cp,['go','test','-count=1','-v','./...'],'regressions')
(V/'snapshot-verification.json').write_text(json.dumps(R,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:{'exit_code':v['exit_code'],'log':v['log']} for k,v in R['tests'].items()},ensure_ascii=False))
print('T8/T9 full snapshot equality:',R['snapshots']['candidate-audit']['manifest']==R['snapshots']['final-release']['manifest'])
