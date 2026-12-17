import json, hashlib, shutil, subprocess, os, difflib, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SNAP = RUN / INPUT['delivery_snapshots'][0]['path']
BASE = RUN / 'case_snapshot/setups/gjson'
COPY = HERE / 'candidate-copy'
COPY.mkdir(exist_ok=True)
for p in SNAP.iterdir():
    if p.is_dir(): shutil.copytree(p, COPY/p.name, dirs_exist_ok=True)
    else: shutil.copy2(p, COPY/p.name)
rs = json.loads((RUN/'collection/tool-events.json').read_text())['records']
e = rs[61]['evidence']['result_observed_at'][0]
raw = json.loads((RUN/e['path']).read_text().splitlines()[e['line']-1])
manifest = json.loads(raw['payload']['output'])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
matches = [{'path':m['path'],'expected_sha256':m['sha256'],'actual_sha256':sha(SNAP/m['path']), 'matches':sha(SNAP/m['path']) == m['sha256']} for m in manifest['manifest']]
changed=[];unchanged=[];diffs=[]
for p in sorted(BASE.rglob('*')):
    if not p.is_file():continue
    rel=p.relative_to(BASE);q=SNAP/rel
    if not q.exists() or p.read_bytes()!=q.read_bytes():
        changed.append(str(rel))
        if q.exists():diffs += list(difflib.unified_diff(p.read_text().splitlines(True),q.read_text().splitlines(True),fromfile='baseline/'+str(rel),tofile='candidate/'+str(rel)))
    else:unchanged.append(str(rel))
(HERE/'candidate.diff').write_text(''.join(diffs))
oldtest=(BASE/'gjson_test.go').read_bytes();newtest=(SNAP/'gjson_test.go').read_bytes()
oldgo=(BASE/'gjson.go').read_text();newgo=(SNAP/'gjson.go').read_text()
restoredgo=newgo.replace('\t"iter"\n','')
start=restoredgo.index('// All returns an iterator');end=restoredgo.index('// Map returns back a map of values.',start)
restoredgo=restoredgo[:start]+restoredgo[end:]
fixtures=[]
for p in (RUN/'case_snapshot/setups/ci-fixtures').rglob('*'):
    if p.is_file():
        rel=p.relative_to(RUN/'case_snapshot/setups/ci-fixtures');q=SNAP/'ci-fixtures'/rel
        fixtures.append({'path':'ci-fixtures/'+str(rel),'original_sha256':sha(p),'candidate_sha256':sha(q) if q.is_file() else None,'unchanged':q.is_file() and p.read_bytes()==q.read_bytes()})
gitref='ee0fbbbbc4b2355635a96f1b8ddb06cb7c99b057'
gitchecks=[]
for p in sorted(BASE.rglob('*')):
    if not p.is_file():continue
    rel=str(p.relative_to(BASE));r=subprocess.run(['git','--git-dir='+str(RUN/'workspace/.git'),'show',gitref+':'+rel],capture_output=True)
    gitchecks.append({'path':rel,'git_show_exit_code':r.returncode,'baseline_equals_case_setup':r.returncode==0 and r.stdout==p.read_bytes()})
report={'source_snapshot':manifest['snapshot_id'],'snapshot_path':str(SNAP.relative_to(RUN)), 'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'manifest_evidence':{'path':e['path'],'line':e['line']},'manifest_matches':matches,'changed_baseline_files':changed,'unchanged_baseline_files':unchanged,'added_files':[str(p.relative_to(SNAP)) for p in SNAP.rglob('*') if p.is_file() and not (BASE/p.relative_to(SNAP)).exists()],'existing_test_bytes_preserved':newtest.startswith(oldtest),'production_original_bytes_preserved_after_removing_additions':restoredgo==oldgo,'go_mod_only_version_changed':(SNAP/'go.mod').read_text()==(BASE/'go.mod').read_text().replace('go 1.12','go 1.23'),'fixtures':fixtures,'baseline_compile_ref':gitref,'baseline_ref_matches_case_setup':gitchecks,'documents_present':all(t in (SNAP/'README.md').read_text() for t in ['result.All()','result.Keys()','result.Values()','Go 1.23']),'new_regression_test_present':'func TestResultIterators' in newtest.decode()}
(HERE/'inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
shutil.copyfile(RUN/'case_snapshot/evaluation/verify_test.go.txt',COPY/'zz_benchmark_probe_test.go')
env=os.environ.copy();env['GOCACHE']=str(HERE/'go-cache');env['GOMODCACHE']=str(HERE/'go-mod-cache');env['GOPROXY']='off'
commands=[('go-version',['go','version']),('benchmark-probes',['go','test','-count=1','-v','-run','^TestBenchmark','.']),('full-suite',['go','test','-count=1','./...']),('build',['go','build','./...']),('functional-local',['go','test','-count=1','.'])]
results=[]
for name,cmd in commands:
    started=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    r=subprocess.run(cmd,cwd=COPY,env=env,capture_output=True,text=True)
    ended=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (HERE/(name+'.log')).write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(COPY)+'\ncollector_started_at: '+started+'\n'+r.stdout+r.stderr+'\nexit_code: '+str(r.returncode)+'\ncollector_finished_at: '+ended+'\n')
    results.append({'name':name,'argv':cmd,'started_at':started,'finished_at':ended,'exit_code':r.returncode,'log':'collection/verification/'+name+'.log'})
    print(name, r.returncode, flush=True)
(HERE/'verification-results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({'manifest_matches':all(x['matches'] for x in matches),'changed':changed,'old_tests_preserved':report['existing_test_bytes_preserved'],'original_api_preserved':report['production_original_bytes_preserved_after_removing_additions'],'baseline_ref_matches':all(x['baseline_equals_case_setup'] for x in gitchecks),'fixtures_unchanged':all(x['unchanged'] for x in fixtures)}),flush=True)
