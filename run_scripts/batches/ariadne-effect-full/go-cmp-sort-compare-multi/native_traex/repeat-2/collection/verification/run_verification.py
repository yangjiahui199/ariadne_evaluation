import json, os, subprocess, sys
from pathlib import Path
from datetime import datetime, timezone
V=Path(__file__).resolve().parent
name=sys.argv[1]
patterns={'primary-contract':'TestBenchmarkSliceCompare','secondary-contract':'TestBenchmarkMapCompare','compatibility':'TestBenchmarkSortCompatibility','candidate-audit':'^TestBenchmark','regression-tests':'^TestSortOptionsComparisonFunctions$'}
cwd=V/'copies'/name
cmd=['go','test','-count=1','-v','-run',patterns[name],'.']
cwd=cwd/'cmp/cmpopts'
env=dict(os.environ,GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOTOOLCHAIN='local')
start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
r=subprocess.run(cmd,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
meta=dict(delivery_id=name,origin='collector',command=cmd,cwd=str(cwd.relative_to(V)),started_at=start,finished_at=end,exit_code=r.returncode)
(V/(name+'-probe.log')).write_text(json.dumps(meta,ensure_ascii=False)+'\n'+r.stdout+'\nEXIT_CODE='+str(r.returncode)+'\n')
(V/(name+'-probe.json')).write_text(json.dumps(meta,indent=2)+'\n')
print(name,'exit',r.returncode,r.stdout[-450:])
