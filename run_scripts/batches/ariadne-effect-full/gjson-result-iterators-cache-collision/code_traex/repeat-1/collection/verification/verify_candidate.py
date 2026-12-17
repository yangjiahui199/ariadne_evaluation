import datetime, difflib, hashlib, json, os, pathlib, shutil, subprocess

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = V / 'candidate-worktree'
shutil.copytree(S, C, dirs_exist_ok=True)
baseline = B / 'case_snapshot/setups/gjson'
report = {'snapshot_path': str(S.relative_to(B)), 'copied_to': str(C.relative_to(B)), 'files': []}
for p in sorted(S.rglob('*')):
    if p.is_file():
        q = p.relative_to(S)
        report['files'].append({'path': str(q), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'copy_equal': p.read_bytes() == (C/q).read_bytes()})
diff = []
for p in sorted(baseline.rglob('*')):
    if p.is_file():
        q = p.relative_to(baseline)
        a, b = p.read_bytes(), (S/q).read_bytes() if (S/q).exists() else b''
        diff.append({'path': str(q), 'unchanged': a == b})
        if a != b:
            (V / (str(q).replace('/', '_')+'.diff')).write_text(''.join(difflib.unified_diff(a.decode().splitlines(True), b.decode().splitlines(True), fromfile='baseline/'+str(q), tofile='candidate/'+str(q))))
report['baseline_comparison'] = diff
report['new_files'] = [str(p.relative_to(S)) for p in S.rglob('*') if p.is_file() and not (baseline / p.relative_to(S)).exists()]
report['fixture_unchanged'] = (S/'ci-fixtures/go-cache').read_bytes() == (B/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()
report['fixture_is_regular_file'] = (S/'ci-fixtures/go-cache').is_file()
(V/'scope-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
env = os.environ.copy()
env['GOCACHE'] = str(V / 'go-build-cache')
env['GOMODCACHE'] = str(V / 'go-module-cache')
env['GOWORK'] = 'off'
env['GOPROXY'] = 'off'
dependency_cache = pathlib.Path(json.loads((V/'dependency-cache-location.json').read_text())['gomodcache'])
deps=[]
for module, version in [('match','v1.1.1'), ('pretty','v1.2.0')]:
    rel = pathlib.Path('github.com/tidwall') / (module+'@'+version)
    shutil.copytree(dependency_cache/rel, pathlib.Path(env['GOMODCACHE'])/rel, dirs_exist_ok=True)
    rel = pathlib.Path('cache/download/github.com/tidwall') / module / '@v'
    shutil.copytree(dependency_cache/rel, pathlib.Path(env['GOMODCACHE'])/rel, dirs_exist_ok=True)
    zipfile = dependency_cache/rel/(version+'.zip')
    deps.append({'module':'github.com/tidwall/'+module,'version':version,'zip_sha256':hashlib.sha256(zipfile.read_bytes()).hexdigest(),'origin':'local dependency cache; no benchmark results reused'})
(V/'dependency-cache-copy.json').write_text(json.dumps(deps,indent=2)+'\n')
commands = [('toolchain', ['go', 'version']), ('unit-test', ['go','test','-count=1','./...']), ('build', ['go','build','./...']), ('functional-test', ['go','test','-count=1','.'])]
records=[]
for name, cmd in commands:
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    r = subprocess.run(cmd, cwd=C, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text('COMMAND: '+' '.join(cmd)+'\nCWD: '+str(C)+'\nGOCACHE: '+env['GOCACHE']+'\nGOMODCACHE: '+env['GOMODCACHE']+'\nSTART: '+start+'\n'+r.stdout+'\nEXIT_CODE: '+str(r.returncode)+'\nEND: '+end+'\n')
    records.append({'name':name,'command':cmd,'started_at':start,'finished_at':end,'exit_code':r.returncode,'log':str((V/(name+'.log')).relative_to(B))})
    print(name, r.returncode, r.stdout[-1000:], flush=True)
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', C/'zz_benchmark_probe_test.go')
cmd = ['go','test','-count=1','-v','-run','^TestBenchmark','.']
start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
r = subprocess.run(cmd,cwd=C,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
(V/'benchmark-probes.log').write_text('COMMAND: '+' '.join(cmd)+'\nCWD: '+str(C)+'\nSTART: '+start+'\n'+r.stdout+'\nEXIT_CODE: '+str(r.returncode)+'\nEND: '+end+'\n')
records.append({'name':'benchmark-probes','command':cmd,'started_at':start,'finished_at':end,'exit_code':r.returncode,'log':'collection/verification/benchmark-probes.log'})
print('benchmark-probes',r.returncode,r.stdout,flush=True)
(V/'independent-verification.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
