import json, pathlib, shutil, subprocess, os, datetime
V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json'))
out=[]
for n,s in enumerate(I['delivery_snapshots'][:7],2):
    root=V/('round-'+str(n)); shutil.copytree(B/s['path'],root,dirs_exist_ok=True)
    tmp=root/'.verification-tmp'; tmp.mkdir(exist_ok=True)
    env=os.environ.copy(); env['TMPDIR']=str(tmp); env['GOCACHE']=str(V/'go-cache'); env['GOMODCACHE']=str(V/'go-mod-cache')
    cmd=['python3',str(B/'case_snapshot/evaluation/verify_round.py'),'--round',str(n)]
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=180)
    log=V/('round-'+str(n)+'-probe.log'); log.write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(root)+'\n'+p.stdout+p.stderr+'\nexit_code: '+str(p.returncode)+'\n')
    out.append(dict(round=n,delivery_id=s['delivery_id'],command=cmd,cwd=str(root.relative_to(B)),exit_code=p.returncode,log=str(log.relative_to(B)),started_at=start,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')))
    print(n,p.returncode,flush=True)
(V/'verification-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
