import pathlib,json,shutil,subprocess,os,datetime
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
os.environ['TMPDIR']=str(V/'tmp'); (V/'tmp').mkdir(exist_ok=True)
os.environ['GOCACHE']=str(V/'go-cache')
result=[]
for n,s in enumerate(I['delivery_snapshots'][:7],2):
    target=V/f'round-{n}'
    shutil.copytree(B/s['path'],target,dirs_exist_ok=True,symlinks=True)
    argv=['python3',str(B/'case_snapshot/evaluation/verify_round.py'),'--round',str(n)]
    start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    p=subprocess.run(argv,cwd=target,capture_output=True,timeout=180)
    log=V/f'round-{n}-probe.log'; log.write_bytes(p.stdout+p.stderr)
    entry=dict(round=n,delivery_id=s['delivery_id'],cwd=str(target.relative_to(B)),argv=argv,exit_code=p.returncode,log=str(log.relative_to(B)),started_at=start,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
    result.append(entry)
    (V/'probe-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('round',n,'exit',p.returncode,flush=True)
