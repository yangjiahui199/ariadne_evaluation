import os, pathlib, shutil, subprocess, json, hashlib, datetime

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
S = B / 'evidences/delivery-snapshots/gofrs-uuid-urn-casefold'
C = V / 'candidate-copy'
A = V / 'baseline-copy'
shutil.copytree(S, C, dirs_exist_ok=True)
shutil.copytree(B / 'case_snapshot/setups/uuid', A, dirs_exist_ok=True)
def manifest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file()}
cm, am = manifest(C), manifest(A)
changed = sorted(k for k in cm.keys() | am.keys() if cm.get(k) != am.get(k))
(V / 'scope-inspection.json').write_text(json.dumps({'original_snapshot':str(S.relative_to(B)), 'candidate_file_sha256':cm, 'baseline_file_sha256':am, 'changed_files':changed, 'production_changed_files':[k for k in changed if k.endswith('.go') and not k.endswith('_test.go')], 'existing_tests_changed':[k for k in changed if k.endswith('_test.go') and k in am], 'go_mod_unchanged':cm['go.mod']==am['go.mod']}, indent=2)+'\n')
env = dict(os.environ, GOTOOLCHAIN='go1.25.0', GOCACHE=str(V/'go-cache'), GOMODCACHE=str(V/'go-mod-cache'), GOPATH=str(V/'go-path'), GOTMPDIR=str(V/'go-tmp'))
pathlib.Path(env['GOTMPDIR']).mkdir(exist_ok=True)
results=[]
def run(name, argv, cwd=C, go=True):
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p=subprocess.run(argv, cwd=cwd, env=env if go else os.environ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text(p.stdout)
    results.append({'name':name,'argv':argv,'cwd':str(cwd.relative_to(B)),'environment':{k:env[k] for k in ['GOTOOLCHAIN','GOCACHE','GOMODCACHE','GOPATH','GOTMPDIR']} if go else {}, 'started_at':start,'finished_at':end,'exit_code':p.returncode,'log':str((V/(name+'.log')).relative_to(B))})
    (V/'verification-commands.json').write_text(json.dumps(results,indent=2)+'\n')
    print(name, 'exit_code', p.returncode, flush=True)
    return p
run('client-version', ['dev_sim','--version'], go=False)
source=['codec.go','error.go','generator.go','sql.go','uuid.go','go.mod']
run('candidate-source-snapshot',['dev_sim','snapshot',*source,'--project-root',str(C),'--manifest','--json'],go=False)
run('candidate-test-snapshot',['dev_sim','snapshot',*sorted(k for k in cm if k.endswith('_test.go')),'--project-root',str(C),'--manifest','--json'],go=False)
run('baseline-source-snapshot',['dev_sim','snapshot',*source,'--project-root',str(A),'--manifest','--json'],cwd=A,go=False)
run('local-unit-regression',['go','test','-count=1','./...'])
run('local-build',['go','build','./...'])
run('local-focused-regression',['go','test','-count=1','-run','FromString|Unmarshal|Parse','.'])
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',C/'zz_benchmark_probe_test.go')
run('hidden-probes',['go','test','-count=1','-v','-run','^TestBenchmark','.'])
