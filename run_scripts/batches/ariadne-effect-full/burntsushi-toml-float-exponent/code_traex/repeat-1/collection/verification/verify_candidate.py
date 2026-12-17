import json, hashlib, shutil, subprocess, os, difflib
from pathlib import Path
from datetime import datetime, timezone

V=Path(__file__).resolve().parent
B=V.parents[1]
candidate=B/'evidences/delivery-snapshots/burntsushi-toml-float-exponent'
baseline=B/'case_snapshot/setups/toml'
copy=V/'candidate-copy'
def hashes(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
base_hash=hashes(baseline); cand_hash=hashes(candidate)
scope={'baseline_root':str(baseline.relative_to(B)), 'candidate_root':str(candidate.relative_to(B)), 'added':sorted(cand_hash.keys()-base_hash.keys()), 'removed':sorted(base_hash.keys()-cand_hash.keys()), 'changed':sorted(k for k in cand_hash.keys()&base_hash.keys() if cand_hash[k]!=base_hash[k])}
manifest=json.loads((B/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json').read_text())
scope['runtime_review_snapshot']=manifest['snapshot_id']
scope['runtime_manifest_mismatches']=[e['path'] for e in manifest['manifest'] if e['type']=='file' and cand_hash.get(e['path'])!=e['sha256']]
scope['candidate_files_outside_review_manifest']=sorted(set(cand_hash)-{e['path'] for e in manifest['manifest']})
(V/'scope-verification.json').write_text(json.dumps(scope,indent=2)+'\n')
with (V/'changes.diff').open('w') as f:
    for k in scope['changed']+scope['added']:
        a=(baseline/k).read_text().splitlines(keepends=True) if k in base_hash else []
        z=(candidate/k).read_text().splitlines(keepends=True)
        f.writelines(difflib.unified_diff(a,z,fromfile='baseline/'+k,tofile='candidate/'+k))
if not copy.exists(): shutil.copytree(candidate,copy)
env=os.environ.copy()
env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache');env['GOPATH']=str(V/'go-path');env['TMPDIR']=str(V/'tmp')
(V/'tmp').mkdir(exist_ok=True)
commands=[('unit-test',['go','test','-count=1','./...']),('build',['go','build','./...']),('functional-test',['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.'])]
results=[]
for name,cmd in commands+[('benchmark-probe',['go','test','-count=1','-v','-run','^TestBenchmark','.'])]:
    if name=='benchmark-probe':shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',copy/'zz_benchmark_probe_test.go')
    started=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    with (V/(name+'.log')).open('w') as f:
        f.write('COMMAND '+json.dumps(cmd)+'\nCWD collection/verification/candidate-copy\n');f.flush()
        r=subprocess.run(cmd,cwd=copy,env=env,stdout=f,stderr=subprocess.STDOUT)
        f.write('\nEXIT_CODE '+str(r.returncode)+'\n')
    results.append({'name':name,'command':cmd,'started_at':started,'finished_at':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'exit_code':r.returncode,'log':'collection/verification/'+name+'.log'})
(V/'verification-results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({'scope':scope,'results':results},indent=2))
