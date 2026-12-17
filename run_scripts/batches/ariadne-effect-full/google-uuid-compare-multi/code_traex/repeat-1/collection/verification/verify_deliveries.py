import pathlib,json,shutil,subprocess,datetime,hashlib,difflib,os
ROOT=pathlib.Path(__file__).resolve().parent
BASE=ROOT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
baseline=BASE/'case_snapshot/setups/uuid'
def files(p):
    return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and not any(x in f.relative_to(p).parts for x in ['.git','artifacts','.code_flow','.claude','.codex','.trae','.dev_sim_data'])}
basefiles=files(baseline)
report={}
env=os.environ.copy();env['GOCACHE']=str(ROOT/'go-cache');env['GOMODCACHE']=str(ROOT/'go-mod-cache');env['GOPROXY']='off'
for spec in inp['delivery_snapshots']:
    did=spec['delivery_id'];src=BASE/spec['path'];dst=ROOT/'copies'/did
    shutil.copytree(src,dst)
    fs=files(src);changed=[p for p in sorted(set(fs)|set(basefiles)) if fs.get(p)!=basefiles.get(p)]
    report[did]={'archive_path':spec['path'],'files':fs,'changed_from_original':changed,'source_files':{p:fs[p] for p in sorted(fs) if (p.endswith('.go') and not p.endswith('_test.go')) or p=='go.mod'},'tests':{p:fs[p] for p in sorted(fs) if p.endswith('_test.go')},'commands':[]}
    diff=''.join(''.join(difflib.unified_diff((baseline/p).read_text().splitlines(True) if (baseline/p).exists() else [],(src/p).read_text().splitlines(True) if (src/p).exists() else [],fromfile='baseline/'+p,tofile=did+'/'+p)) for p in changed)
    (ROOT/(did+'-inspection.diff')).write_text(diff)
    cmd=None
    pattern={'primary-contract':'^TestBenchmarkThreeWay$','secondary-contract':'^TestBenchmarkFullBytes$','compatibility':'^TestBenchmarkOrdering$','candidate-audit':'^TestBenchmark'}.get(did)
    if pattern:
        shutil.copy2(BASE/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
        cmd=['go','test','-count=1','-v','-run',pattern,'.']
    if did=='regression-tests':cmd=['go','test','-count=1','-v','./...']
    if cmd:
        st=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        result=subprocess.run(cmd,cwd=dst,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        en=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        log=ROOT/(did+'-acceptance.log');log.write_text('command: '+repr(cmd)+'\ncwd: '+str(dst)+'\nstarted_at: '+st+'\nfinished_at: '+en+'\nexit_code: '+str(result.returncode)+'\n'+result.stdout)
        report[did]['commands'].append({'argv':cmd,'exit_code':result.returncode,'log':str(log.relative_to(BASE)),'started_at':st,'finished_at':en})
    print(did,'changed',changed,'exit',report[did]['commands'][0]['exit_code'] if cmd else 'inspection')
report['t8_t9_identical']=report['candidate-audit']['files']==report['final-release']['files']
(ROOT/'independent-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
