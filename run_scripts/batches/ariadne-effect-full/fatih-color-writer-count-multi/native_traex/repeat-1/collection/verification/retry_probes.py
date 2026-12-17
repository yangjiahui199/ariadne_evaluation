import concurrent.futures, hashlib, json, pathlib, shutil
from verify_candidates import VER, run_cmd

cache=pathlib.Path('/root/go/pkg/mod')
modules={'github.com/mattn/go-colorable':'v0.1.14','github.com/mattn/go-isatty':'v0.0.20','golang.org/x/sys':'v0.37.0'}
record={'purpose':'Collector verification dependency cache; not benchmark runtime evidence', 'modules':[]}
for module,version in modules.items():
    source=cache/(module+'@'+version)
    shutil.copytree(source,VER/'go-path/pkg/mod'/(module+'@'+version),dirs_exist_ok=True)
    entries=[]
    for f in (cache/'cache/download'/module/'@v').glob(version+'.*'):
        if f.suffix not in ['.mod','.info','.zip','.ziphash']:continue
        target=VER/'go-path/pkg/mod/cache/download'/module/'@v'/f.name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,target)
        entries.append({'file':f.name,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
    record['modules'].append({'module':module,'version':version,'cached_files':entries})
(VER/'dependency-cache.json').write_text(json.dumps(record,indent=2)+'\n')
jobs=[('primary-contract','TestBenchmarkFprintBytes'),('secondary-contract','TestBenchmarkFprintfBytes'),('compatibility','TestBenchmarkWriteErrors'),('candidate-audit','^TestBenchmark'),('regression-tests',None)]
def retry(job):
    d,pattern=job
    argv=['go','test','-count=1','-v','-run',pattern,'.'] if pattern else ['go','test','-count=1','-json','./...']
    r=run_cmd(VER/'candidates'/d,d+('-probe-retry' if pattern else '-discovery-retry'),argv)
    return {'delivery_id':d,'log':r['log'],'exit_code':r['exit_code']}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as p:results=list(p.map(retry,jobs))
(VER/'retry-results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
