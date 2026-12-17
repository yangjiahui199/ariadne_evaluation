import shutil, subprocess, json, os
from inspect_run import BASE,V,INPUT,identity
results={}
for d in INPUT['delivery_snapshots']:
    name=d['delivery_id'];root=BASE/d['path'];sid,entries=identity(root)
    results[name]={'source_snapshot':sid,'path':d['path'],'entries':entries,'snapshot_at':d['snapshot_at'],'checks':{}}
    dst=V/'copies'/name
    shutil.copytree(root,dst,dirs_exist_ok=True)
    if name in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
        shutil.copy2(BASE/'case_snapshot/evaluation/verify_test.go.txt',dst/'cmp/cmpopts/zz_benchmark_probe_test.go')
        probe={'primary-contract':'TestBenchmarkSliceCompare','secondary-contract':'TestBenchmarkMapCompare','compatibility':'TestBenchmarkSortCompatibility','candidate-audit':'^TestBenchmark'}[name]
        commands=[(['go','test','-count=1','-v','-run',probe,'.'],dst/'cmp/cmpopts','probe')]
    elif name=='regression-tests':
        commands=[(['go','test','-count=1','-v','./...'],dst,'regression')]
    else:commands=[]
    env=os.environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOPATH']=str(V/'go-path');env['GOTOOLCHAIN']='local';env['GOPROXY']='off'
    for cmd,cwd,tag in commands:
        p=subprocess.run(cmd,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
        log=V/(name+'-'+tag+'.log')
        log.write_text('COMMAND '+json.dumps(cmd)+'\nCWD '+str(cwd)+'\n'+p.stdout+'\nEXIT_CODE '+str(p.returncode)+'\n')
        results[name]['checks'][tag]={'exit_code':p.returncode,'log':str(log.relative_to(BASE))}
        print(name,tag,p.returncode,flush=True)
    (V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
