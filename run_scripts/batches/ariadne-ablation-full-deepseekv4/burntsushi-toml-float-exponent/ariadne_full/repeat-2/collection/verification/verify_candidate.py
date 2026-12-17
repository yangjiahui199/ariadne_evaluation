from investigate import B,V,I,read
import shutil,subprocess,json,hashlib,datetime,difflib
snapshot=B/I['delivery_snapshots'][0]['path']
candidate=V/'candidate-copy'
shutil.copytree(snapshot,candidate,dirs_exist_ok=True)
manifest=read('evidences/dev-flow/worktree/baseline.json')['raw']['manifest']
baseline={e['path']:e['sha256'] for e in manifest if e['type']=='file'}
actual={str(p.relative_to(snapshot)):hashlib.sha256(p.read_bytes()).hexdigest() for p in snapshot.rglob('*') if p.is_file()}
scope={'snapshot_path':str(snapshot.relative_to(B)),'source_snapshot':read('evidences/dev-flow/implementations/source.json')['source_snapshot'], 'baseline_snapshot':read('evidences/dev-flow/worktree/baseline.json')['raw']['snapshot_id'],'added':sorted(actual.keys()-baseline.keys()),'removed':sorted(baseline.keys()-actual.keys()),'modified':sorted(k for k in actual.keys()&baseline.keys() if actual[k]!=baseline[k]),'candidate_file_count':len(actual)}
(V/'scope-verification.json').write_text(json.dumps(scope,indent=2)+'\n')
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',candidate/'zz_benchmark_probe_test.go')
commands=[('probe',['go','test','-count=1','-v','-run','^TestBenchmark','.']),('unit',['go','test','-count=1','./...']),('build',['go','build','./...']),('functional',['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.'])]
results=[]
for name,argv in commands:
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    r=subprocess.run(argv,cwd=candidate,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    log=V/(name+'.log');log.write_text(r.stdout)
    results.append({'name':name,'argv':argv,'cwd':str(candidate.relative_to(B)),'started_at':start,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),'exit_code':r.returncode,'log_path':str(log.relative_to(B))})
(V/'verification-results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(scope));print(json.dumps(results));print((V/'probe.log').read_text())
