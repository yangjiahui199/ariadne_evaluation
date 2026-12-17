import pathlib, json, shutil, subprocess, datetime
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
x=json.loads((B/'collection/collect-input.json').read_text())
results=[]
for n,s in enumerate(x['delivery_snapshots'][:7],2):
    dst=V/f'round-{n}'
    if not dst.exists():shutil.copytree(B/s['path'],dst)
    cmd=['python3',str(B/'case_snapshot/evaluation/verify_round.py'),'--round',str(n)]
    start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    r=subprocess.run(cmd,cwd=dst,capture_output=True,text=True,timeout=240)
    logfile=V/f'round-{n}-probe.log'
    logfile.write_text('COMMAND '+json.dumps(cmd)+'\nCWD '+str(dst)+'\nSTARTED '+start+'\n'+r.stdout+r.stderr+'\nEXIT_CODE '+str(r.returncode)+'\n')
    results.append({'round':n,'delivery_id':s['delivery_id'],'command':cmd,'exit_code':r.returncode,'log':str(logfile.relative_to(B))})
    print('ROUND',n,'exit',r.returncode,flush=True)
(V/'probe-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
