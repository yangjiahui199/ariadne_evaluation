from collect_lib import *
import shutil, subprocess, os

results=[]; env=dict(os.environ,GOCACHE=str(V/'go-cache'),GOPROXY='off',GOSUMDB='off',GOTOOLCHAIN='local')
for snap in INPUT['delivery_snapshots']:
    did=snap['delivery_id']; dest=V/'copies'/did
    if not dest.exists(): shutil.copytree(B/snap['path'],dest)
    commands=[]
    probe={'primary-contract':'^TestBenchmarkThreeWay$','secondary-contract':'^TestBenchmarkFullBytes$','compatibility':'^TestBenchmarkOrdering$','candidate-audit':'^TestBenchmark'}
    if did in probe:
        shutil.copyfile(S/'evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
        commands.append(['go','test','-count=1','-v','-run',probe[did],'.'])
    elif did=='regression-tests':commands.append(['go','test','-count=1','-v','./...'])
    for cmd in commands:
        p=subprocess.run(cmd,cwd=dest,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        log=V/f'{did}.verification.log'
        log.write_text('COMMAND: '+ ' '.join(cmd)+'\nCWD: '+str(dest)+'\n'+p.stdout+'\nEXIT_CODE: '+str(p.returncode)+'\n')
        results.append(dict(delivery_id=did,command=cmd,exit_code=p.returncode,log=str(log.relative_to(B))))
        print(did,p.returncode,p.stdout[-200:])
(V/'verification-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
