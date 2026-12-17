import pathlib, json, shutil, subprocess, hashlib, datetime
R = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
inp = json.load(open(R/'collection/collect-input.json'))
baseline = R/'case_snapshot/setups/go-cmp'
def manifest(p):
    return {str(f.relative_to(p)): hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and (str(f.relative_to(p)).startswith('cmp/') or str(f.relative_to(p))=='go.mod')}
bm = manifest(baseline)
out = {}
jobs = {'primary-contract':'TestBenchmarkSliceCompare','secondary-contract':'TestBenchmarkMapCompare','compatibility':'TestBenchmarkSortCompatibility','candidate-audit':'^TestBenchmark','regression-tests':'TestSortSlicesCompare|TestSortMapsCompare|TestPanic/Sort|TestOptions/Sort'}
for d in inp['delivery_snapshots']:
    did=d['delivery_id']; p=R/d['path']; m=manifest(p)
    changed=sorted(k for k in set(bm)|set(m) if bm.get(k)!=m.get(k))
    out[did]={'manifest':m,'changed_vs_baseline':changed,'archive_tree_sha256':d['archive_tree_sha256']}
    if did not in jobs: continue
    dest=V/'copies'/did
    shutil.copytree(p,dest,ignore=shutil.ignore_patterns('.git','.trae','.codex','.claude','.code_flow','artifacts','.dev_sim_data'),dirs_exist_ok=True)
    if did!='regression-tests': shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',dest/'cmp/cmpopts/zz_benchmark_probe_test.go')
    cmd=['go','test','-count=1','-v','-run',jobs[did],'.']
    log=V/(did+'-acceptance.log')
    env=__import__('os').environ.copy(); env['GOCACHE']=str(V/'go-cache'); env['GOTMPDIR']=str(V/'go-tmp'); (V/'go-tmp').mkdir(exist_ok=True)
    started=datetime.datetime.now(datetime.timezone.utc).isoformat()
    result=subprocess.run(cmd,cwd=dest/'cmp/cmpopts',capture_output=True,text=True,env=env)
    log.write_text('origin=collector\ncommand='+__import__('shlex').join(cmd)+'\ncwd='+str(dest/'cmp/cmpopts')+'\nstarted_at='+started+'\n'+result.stdout+result.stderr+'\nexit_code='+str(result.returncode)+'\n')
    out[did].update(exit_code=result.returncode,log=str(log.relative_to(R)),command=cmd)
    print(did,'exit',result.returncode,flush=True)
out['t8_t9_identical']=out['candidate-audit']['manifest']==out['final-release']['manifest']
(V/'snapshot-verification.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
