from evidence_helpers import *
import shutil, subprocess, concurrent.futures, os, difflib
base=B/'case_snapshot/setups/go-cmp'
manifest={};scope=sorted(str(p.relative_to(base)) for p in base.rglob('*') if p.is_file())
for d in I['delivery_snapshots']:
    src=B/d['path'];entries=[];changes=[]
    paths=sorted(set(scope)|{str(p.relative_to(src)) for p in src.rglob('*') if p.is_file() and (p.suffix=='.go' or p.name in ['go.mod','go.sum'])})
    for name in paths:
        p=src/name;h=hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
        entries.append({'path':name,'sha256':h})
        if not (base/name).exists() or not p.exists() or p.read_bytes()!=(base/name).read_bytes():changes.append(name)
    digest=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    manifest[d['delivery_id']]={'source_snapshot':'sha256:'+digest,'snapshot_at':d['snapshot_at'],'archive_path':d['path'],'scope':'all original repository source/test/documentation files plus added .go/go.mod/go.sum; excludes runtime directories, caches, build outputs and reports','files':entries,'changed_files_against_original':changes,'outside_allowed_scope':[p for p in changes if p not in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go','go.mod'] and not (p.startswith('cmp/cmpopts/') and p.endswith('_test.go'))]}
    dif=''.join(''.join(difflib.unified_diff((base/f).read_text().splitlines(True) if (base/f).exists() else [],(src/f).read_text().splitlines(True),fromfile='original/'+f,tofile=d['delivery_id']+'/'+f)) for f in changes)
    (V/(d['delivery_id']+'-source.diff')).write_text(dif)
(V/'source-manifests.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
def verify(d,pattern):
    src=B/'evidences/delivery-snapshots'/d;dest=V/'copies'/d
    shutil.copytree(src,dest,dirs_exist_ok=True)
    shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dest/'cmp/cmpopts/zz_benchmark_probe_test.go')
    cmd=['go','test','-count=1','-v','-run',pattern,'.']
    env=dict(os.environ,GOCACHE=str(V/'go-cache'),GOPATH=str(V/'go-path'),GOPROXY='off',GOSUMDB='off',GOTOOLCHAIN='local')
    r=subprocess.run(cmd,cwd=dest/'cmp/cmpopts',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
    (V/(d+'-probe.log')).write_text('command: '+repr(cmd)+'\ncwd: '+str(dest/'cmp/cmpopts')+'\nexit_code: '+str(r.returncode)+'\n'+r.stdout)
    return d,{'command':cmd,'cwd':str(dest/'cmp/cmpopts'),'exit_code':r.returncode,'log':'collection/verification/'+d+'-probe.log'}
jobs=[('primary-contract','^TestBenchmarkSliceCompare$'),('secondary-contract','^TestBenchmarkMapCompare$'),('compatibility','^TestBenchmarkSortCompatibility$'),('regression-tests','^(TestOptions|TestPanics|TestSortSlicesStable|TestSortSlicesNotInPlace|TestSortMapsPartialOrder)$'),('candidate-audit','^TestBenchmark')]
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    results=dict(pool.map(lambda j:verify(*j),jobs))
(V/'probe-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
for d,r in results.items():print(d,r['exit_code'])
