import os, pathlib, subprocess, json, datetime
V=pathlib.Path(__file__).resolve().parent
env=dict(os.environ,PATH=str(V/'go-mod-cache/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64/bin')+os.pathsep+os.environ['PATH'],GOTOOLCHAIN='go1.25.0',GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOPATH=str(V/'go-path'),GOTMPDIR=str(V/'go-tmp'),GOPROXY='off')
results=[]
for name,args in [('local-unit-regression-retry2',['test','-count=1','./...']),('local-build-retry2',['build','./...']),('local-focused-regression-retry2',['test','-count=1','-run','FromString|Unmarshal|Parse','.']),('hidden-probes-retry2',['test','-count=1','-v','-run','^TestBenchmark','.'])]:
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p=subprocess.run(['go',*args],cwd=V/'candidate-copy',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text(p.stdout)
    results.append(dict(name=name,argv=['go',*args],cwd='collection/verification/candidate-copy',environment={k:env[k] for k in ['GOTOOLCHAIN','GOCACHE','GOMODCACHE','GOPATH','GOTMPDIR','GOPROXY']},started_at=start,finished_at=end,exit_code=p.returncode,log='collection/verification/'+name+'.log'))
    (V/'verification-retry2-commands.json').write_text(json.dumps(results,indent=2)+'\n')
    print(name,p.returncode,flush=True)
