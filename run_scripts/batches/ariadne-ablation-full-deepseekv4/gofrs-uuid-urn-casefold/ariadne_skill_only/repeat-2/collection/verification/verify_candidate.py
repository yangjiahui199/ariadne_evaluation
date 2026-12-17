import os, subprocess, json
from datetime import datetime, timezone
from evidence_helpers import V

env=os.environ.copy()
env['PATH']='/root/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64/bin:'+env['PATH']
env['GOTOOLCHAIN']='go1.25.0'
env['GOCACHE']=str(V/'go-cache-retry')
env['GOMODCACHE']=str(V/'go-mod-cache-retry')
commands=[('hidden-probe',['go','test','-count=1','-v','-run','^TestBenchmark','.']),('full-regression',['go','test','-count=1','./...']),('local-build',['go','build','./...']),('focused-regression',['go','test','-count=1','-run','FromString|Unmarshal|Parse','.'])]
results=[]
for name,cmd in commands:
    start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    r=subprocess.run(cmd,cwd=V/'candidate-copy',env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
    log='collection/verification/'+name+'-retry.log'
    (V/(name+'-retry.log')).write_text(r.stdout)
    results.append({'name':name,'argv':cmd,'GOTOOLCHAIN':'go1.25.0','toolchain_path':'/root/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64/bin/go','cwd':'collection/verification/candidate-copy','started_at':start,'finished_at':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'exit_code':r.returncode,'log':log})
    print(name,r.returncode,r.stdout[:1500],flush=True)
(V/'independent-verification-retry.json').write_text(json.dumps({'snapshot_path':'evidences/delivery-snapshots/gofrs-uuid-urn-casefold','commands':results},indent=2)+'\n')
