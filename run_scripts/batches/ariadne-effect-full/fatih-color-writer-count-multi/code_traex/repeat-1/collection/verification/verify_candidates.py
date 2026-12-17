import pathlib,json,shutil,subprocess,os,datetime,hashlib,concurrent.futures
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
jobs={'primary-contract':'^TestBenchmarkFprintBytes$','secondary-contract':'^TestBenchmarkFprintfBytes$','compatibility':'^TestBenchmarkWriteErrors$','regression-tests':'^TestFprintFprintfRegression$','candidate-audit':'^TestBenchmark'}
for mod,ver in [('github.com/mattn/go-colorable','v0.1.14'),('github.com/mattn/go-isatty','v0.0.20'),('golang.org/x/sys','v0.37.0')]:
    shutil.copytree(pathlib.Path('/root/go/pkg/mod')/(mod+'@'+ver),V/'go-mod-cache'/(mod+'@'+ver),dirs_exist_ok=True)
    shutil.copytree(pathlib.Path('/root/go/pkg/mod/cache/download')/mod,V/'go-mod-cache/cache/download'/mod,dirs_exist_ok=True)
env=os.environ.copy();env.pop('NO_COLOR',None);env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),GOPATH=str(V/'go-path'),GOPROXY='off')
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
def verify(name,pattern):
    src=B/'evidences/delivery-snapshots'/name;dst=V/'copies'/name
    shutil.copytree(src,dst,dirs_exist_ok=True)
    if name!='regression-tests':shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
    cmd=['go','test','-count=1','-v','-run',pattern,'.']
    start=utc()
    try:
        p=subprocess.run(cmd,cwd=dst,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
        output=p.stdout;code=p.returncode
    except subprocess.TimeoutExpired as e:output=str(e);code=None
    end=utc();log=V/(name+'-probe.log')
    with log.open('a') as f:f.write('\ncommand: env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 '+' '.join(cmd)+'\ncwd: '+str(dst)+'\ncollector_started_at: '+start+'\n'+output+'\nexit_code: '+str(code)+'\ncollector_finished_at: '+end+'\n')
    return dict(delivery_id=name,command=cmd,exit_code=code,started_at=start,finished_at=end,log=str(log.relative_to(B)),probe_executed=('=== RUN' in output))
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool: results=list(pool.map(lambda item:verify(*item),jobs.items()))
out=V/'independent-tests.json'; prior=json.loads(out.read_text()) if out.exists() else []
out.write_text(json.dumps(prior+results,ensure_ascii=False,indent=2))
print(json.dumps(results,ensure_ascii=False,indent=2))
