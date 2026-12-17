import json,os,shutil,subprocess,concurrent.futures,datetime
from pathlib import Path
root=Path.cwd(); b=root.parent.parent; inp=json.load(open(b/'collection/collect-input.json')); tmp=root/'tmp';tmp.mkdir(exist_ok=True)
env=os.environ.copy();env.update(TMPDIR=str(tmp),GOCACHE=str(root/'go-cache'),GOMODCACHE=str(root/'go-mod-cache'),GOTOOLCHAIN='local',GOPROXY='off')
# Use the existing read-only module cache; compilation outputs stay here.
mod=subprocess.run(['go','env','GOMODCACHE'],capture_output=True,text=True).stdout.strip()
if Path(mod).exists(): env['GOMODCACHE']=mod
for n,s in enumerate(inp['delivery_snapshots'][:7],2):
 dst=root/f'round-{n}'
 if not dst.exists(): shutil.copytree(b/s['path'],dst)
def check(n):
 cmd=['python3',str(b/'case_snapshot/evaluation/verify_round.py'),'--round',str(n)]
 t=datetime.datetime.now(datetime.timezone.utc).isoformat(); p=subprocess.run(cmd,cwd=root/f'round-{n}',env=env,capture_output=True,text=True,timeout=240)
 rec={'round':n,'command':cmd,'cwd':str(root/f'round-{n}'),'started_at':t,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
 (root/f'round-{n}-probe.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2)); (root/f'round-{n}-probe.log').write_text('command: '+' '.join(cmd)+'\nexit_code: '+str(p.returncode)+'\n'+p.stdout+p.stderr)
 return n,p.returncode,p.stderr[-150:]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
 for n,code,out in ex.map(check,range(2,9)): print(n,code,out,flush=True)
