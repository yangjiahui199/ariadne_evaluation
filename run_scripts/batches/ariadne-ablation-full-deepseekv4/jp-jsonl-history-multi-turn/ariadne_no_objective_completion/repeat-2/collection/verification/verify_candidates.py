import json,subprocess,shutil,os,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
I=json.load(open('../collect-input.json')); R=Path(I['run_dir']);V=Path(I['verification_dir']);P=Path(I['case_root'])/'evaluation/verify_round.py'
def verify(pair):
 n,s=pair;target=V/'copies'/s['delivery_id'];shutil.copytree(R/s['path'],target,dirs_exist_ok=True)
 env=os.environ.copy();env['TMPDIR']=str(V/'tmp');env['GOCACHE']=str(V/'go-cache');env['GOTOOLCHAIN']='local';env['GOPROXY']='off';env['GOSUMDB']='off';env['GOMAXPROCS']='2';env['GOFLAGS']='-p=2'
 cmd=['python3',str(P),'--round',str(n)];start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
 try:p=subprocess.run(cmd,cwd=target,env=env,capture_output=True,text=True,timeout=240);code=p.returncode;stdout=p.stdout;stderr=p.stderr
 except subprocess.TimeoutExpired as e:code=None;stdout=str(e.stdout or '');stderr=str(e.stderr or '')+'\nverification timed out'
 (V/f'round-{n}.stdout').write_text(stdout);(V/f'round-{n}.stderr').write_text(stderr)
 data=dict(round=n,delivery_id=s['delivery_id'],source_archive=s['path'],cwd=str(target),command=cmd,environment={k:env[k] for k in ['GOTOOLCHAIN','GOPROXY','GOSUMDB','GOMAXPROCS','GOFLAGS','GOCACHE','TMPDIR']},started_at=start,finished_at=datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),exit_code=code,stdout=f'collection/verification/round-{n}.stdout',stderr=f'collection/verification/round-{n}.stderr')
 (V/f'round-{n}.result.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');print(n,code,stderr[-120:].replace('\n',' '),flush=True)
for folder in ['tmp','go-cache','copies']:(V/folder).mkdir(exist_ok=True)
with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(verify,zip(range(2,9),I['delivery_snapshots'][:7])))
