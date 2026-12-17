import pathlib, json, shutil, hashlib, subprocess, os, datetime
V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
src = R/'evidences/delivery-snapshots/gjson-result-iterators-cache-collision'
copy = V/'candidate-copy'
shutil.copytree(src, copy, dirs_exist_ok=True)
baseline = R/'case_snapshot/setups/gjson'
def hashes(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
before = hashes(src)
base = hashes(baseline)
base['ci-fixtures/go-cache']=hashlib.sha256((R/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()).hexdigest()
delta = {p: {'baseline':base.get(p),'candidate':before.get(p)} for p in sorted(base.keys()|before.keys()) if base.get(p)!=before.get(p)}
fixture = src/'ci-fixtures/go-cache'
scope = {
 'source_archive':str(src.relative_to(R)), 'candidate_hashes':before,
 'changed_files':delta,
 'allowed_changes':set(delta)=={'README.md','gjson.go','gjson_iter_test.go','go.mod'},
 'protected_files_unchanged':all(before.get(p)==h for p,h in base.items() if p not in {'README.md','gjson.go','go.mod'}),
 'go_mod_only_version_changed':(baseline/'go.mod').read_text().replace('go 1.12','go 1.23')==(src/'go.mod').read_text(),
 'fixture_regular_file':fixture.is_file() and not fixture.is_symlink(),
 'fixture_matches_setup':fixture.read_bytes()==(R/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes(),
 'regression_tests_added':before.get('gjson_iter_test.go') is not None,
 'documentation_added':all(x in (src/'README.md').read_text() for x in ['All()','Keys()','Values()']),
}
(V/'scope-verification.json').write_text(json.dumps(scope,indent=2)+'\n')
shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',copy/'zz_benchmark_probe_test.go')
env=os.environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-module-cache')
previous = json.loads((V/'independent-verification.json').read_text()) if (V/'independent-verification.json').exists() else None
if previous:
    for record in previous['results']:
        old = V/(record['name']+'.log')
        archived = V/(record['name']+'-dependency-failure.log')
        if old.exists() and not archived.exists():
            shutil.copyfile(old,archived)
            record['log']='collection/verification/'+archived.name
    for module,version in [('match','v1.1.1'),('pretty','v1.2.0')]:
        origin=pathlib.Path('/root/go/pkg/mod')
        shutil.copytree(origin/'github.com/tidwall'/f'{module}@{version}',V/'go-module-cache/github.com/tidwall'/f'{module}@{version}',dirs_exist_ok=True)
        shutil.copytree(origin/'cache/download/github.com/tidwall'/module,V/'go-module-cache/cache/download/github.com/tidwall'/module,dirs_exist_ok=True)
    env['GOPROXY']='off'
    env['GOSUMDB']='off'
results=[]
for name,cmd in [('toolchain',['go','version']),('original-suite',['go','test','-count=1','./...']),('case-acceptance',['go','test','-count=1','-v','-run','^TestBenchmark','.']),('local-build',['go','build','./...'])]:
    started=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p=subprocess.run(cmd,cwd=copy,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
    finished=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text('COMMAND '+json.dumps(cmd)+'\n'+p.stdout+'\nEXIT_CODE='+str(p.returncode)+'\n')
    results.append(dict(name=name,command=cmd,started_at=started,finished_at=finished,exit_code=p.returncode,log='collection/verification/'+name+'.log'))
assert hashes(src)==before, 'original archive changed'
assert fixture.read_bytes()==(copy/'ci-fixtures/go-cache').read_bytes()
(V/'independent-verification.json').write_text(json.dumps({'origin':'collector','candidate_archive':str(src.relative_to(R)),'results':results,'previous_verification_attempts':previous['results'] if previous else [],'dependency_cache':'Copies of installed match@v1.1.1 and pretty@v1.2.0; Go module checksums match candidate go.sum; GOPROXY/GOSUMDB set off only for collector subprocesses' if previous else None,'original_archive_unchanged':True,'fixture_copy_unchanged':True},indent=2)+'\n')
print(json.dumps({'scope':scope,'results':results},indent=2))
