from evidence_helpers import *
import subprocess, os, shutil, time

logs = V / 'acceptance'
logs.mkdir(exist_ok=True)
copies = V / 'copies'
copies.mkdir(exist_ok=True)
env = os.environ.copy()
env.update(GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'), GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off')
results = {}
expected = json_objects(output(81))[0]
baseline = source_manifest(B/'case_snapshot/setups/uuid')
base_map = {e['path']:e['sha256'] for e in baseline}
for s in INPUT['delivery_snapshots']:
    d=s['delivery_id']
    src=B/s['path']
    man=source_manifest(src)
    source_id = expected['snapshot_id'] if man == expected['manifest'] else 'collector-sha256:' + hashlib.sha256(json.dumps(man,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    target=copies/d
    target.mkdir(exist_ok=True)
    for entry in man:
        p=target/entry['path']
        p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/entry['path'],p)
    changes=[e['path'] for e in man if base_map.get(e['path'])!=e['sha256']]
    missing=[e['path'] for e in baseline if not (src/e['path']).exists()]
    result={'delivery_id':d,'archive_tree_sha256':s['archive_tree_sha256'],'source_snapshot':source_id,'source_manifest':man,'changed_from_baseline':changes,'missing_baseline_files':missing,'matches_runtime_t9_manifest':man==expected['manifest'],'commands':[]}
    def run(args, label):
        start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        p=subprocess.run(args,cwd=target,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        log=logs/(d+'-'+label+'.log')
        log.write_text('cwd: '+str(target)+'\ncommand: '+' '.join(args)+'\ncollector_started_at: '+start+'\ncollector_finished_at: '+end+'\nexit_code: '+str(p.returncode)+'\n'+p.stdout)
        result['commands'].append({'argv':args,'exit_code':p.returncode,'log':str(log.relative_to(B)),'started_at':start,'finished_at':end})
        print(d,label,'exit',p.returncode,flush=True)
    if d in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
        shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', target/'zz_benchmark_probe_test.go')
        names={'primary-contract':'TestBenchmarkThreeWay','secondary-contract':'TestBenchmarkFullBytes','compatibility':'TestBenchmarkOrdering','candidate-audit':'^TestBenchmark'}
        run(['go','test','-count=1','-v','-run',names[d],'.'],'probe')
    if d=='regression-tests':
        run(['go','test','-count=1','-v','./...'],'regression')
    if d=='documentation':
        doc=(src/'util.go').read_text()
        result['documentation']={'has_all_16_bytes':'all 16 bytes' in doc,'has_unsigned':'unsigned byte' in doc,'has_three_way':all(t in doc for t in ['-1','+1','0 if a == b']),'has_non_temporal':'rather than' in doc and 'time ordering' in doc,'has_compatibility_example':'suitable as a sort' in doc and 'Compare(less, greater)' in doc}
    results[d]=result
(logs/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print('Candidate source and acceptance results saved.',flush=True)
