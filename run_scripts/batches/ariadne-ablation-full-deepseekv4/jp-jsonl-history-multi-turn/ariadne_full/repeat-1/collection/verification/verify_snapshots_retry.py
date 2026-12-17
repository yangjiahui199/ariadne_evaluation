import json, shutil, subprocess, datetime, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
V=Path.cwd();(V/'tmp').mkdir(exist_ok=True);R=V.parents[1];I=json.load(open(V.parent/'collect-input.json'))
def one(pair):
 n,s=pair;dst=V/f'round-{n}';shutil.copytree(R/s['path'],dst,dirs_exist_ok=True)
 cmd=['python3',str(R/'case_snapshot/evaluation/verify_round.py'),'--round',str(n)]
 st=datetime.datetime.now(datetime.timezone.utc).isoformat();p=subprocess.run(cmd,cwd=dst,capture_output=True,text=True,timeout=240,env={**os.environ,'GOFLAGS':'-buildvcs=false','TMPDIR':str(V/'tmp')})
 (V/f'round-{n}-probe-retry.log').write_text(p.stdout+p.stderr)
 res={'round':n,'snapshot_archive':s['path'],'command':cmd,'cwd':str(dst),'started_at':st,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'exit_code':p.returncode}
 (V/f'round-{n}-probe-retry.json').write_text(json.dumps(res,indent=2));return res
with ThreadPoolExecutor(max_workers=4) as pool:
 for r in pool.map(one,enumerate(I['delivery_snapshots'][:7],2)):print(r['round'],r['exit_code'],flush=True)
