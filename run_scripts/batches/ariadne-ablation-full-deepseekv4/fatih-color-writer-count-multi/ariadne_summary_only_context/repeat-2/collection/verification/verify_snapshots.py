import json, pathlib, shutil, subprocess, concurrent.futures, hashlib

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
PROBES = {'primary-contract':'TestBenchmarkFprintBytes','secondary-contract':'TestBenchmarkFprintfBytes','compatibility':'TestBenchmarkWriteErrors','candidate-audit':'^TestBenchmark','regression-tests':'TestColor_(Fprint|Fprintf)'}

def verify(s):
    name=s['delivery_id']; src=B/s['path']; dst=V/'copies'/name
    shutil.copytree(src,dst,dirs_exist_ok=True)
    files={str(p.relative_to(src)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
    result={'delivery_id':name,'source_path':s['path'],'files_sha256':files,'commands':[]}
    if name in PROBES:
        if name!='regression-tests':shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
        argv=['env','-u','NO_COLOR','TERM=xterm','CLICOLOR_FORCE=1','go','test','-count=1','-v','-run',PROBES[name],'.']
        proc=subprocess.run(argv,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        log=V/(name+'-probe.log');log.write_text('COMMAND: '+json.dumps(argv)+'\n'+proc.stdout+'\nEXIT_CODE: '+str(proc.returncode)+'\n')
        result['commands'].append({'argv':argv,'exit_code':proc.returncode,'log':str(log.relative_to(B))})
    return result

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(verify,I['delivery_snapshots']))
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
for r in results:print(r['delivery_id'],[(c['exit_code'],c['log']) for c in r['commands']])
