import hashlib, json, pathlib, shutil, subprocess, os

HERE = pathlib.Path(__file__).resolve().parent
ENTRY = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = pathlib.Path(ENTRY['run_dir'])
BASE = json.loads((RUN / 'evidences/dev-flow/worktree/baseline.json').read_text())
BASE_FILES = {x['path']: x.get('sha256') for x in BASE['manifest'] if x['type'] == 'file'}

def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

results = {}
env = os.environ.copy()
env.update(GOCACHE=str(HERE/'go-cache'), GOMODCACHE=str(HERE/'go-mod-cache'), GOTOOLCHAIN='local')
for snap in ENTRY['delivery_snapshots']:
    did = snap['delivery_id']
    original = RUN / snap['path']
    target = HERE / 'candidates' / did
    if target.exists():
        raise RuntimeError('Candidate directory already exists: ' + str(target))
    shutil.copytree(original, target)
    manifest = [{'path':str(p.relative_to(original)), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in sorted(original.rglob('*')) if p.is_file()]
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    differences = [x['path'] for x in manifest if BASE_FILES.get(x['path']) != x['sha256']]
    missing = [p for p in BASE_FILES if (p.startswith('cmp/') or p in ('go.mod','go.sum','README.md','LICENSE','CONTRIBUTING.md'))
               and p not in {x['path'] for x in manifest}]
    result = {'source_snapshot':'collector-sha256:'+digest,
              'snapshot_origin':'collector content identity of the runner archived delivery; snapshot_at remains runner time',
              'original_path':snap['path'], 'runner_snapshot_at':snap['snapshot_at'],
              'manifest_algorithm':'SHA256 of compact sorted-key JSON array of sorted relative-path/file-SHA256 records',
              'manifest':manifest,'baseline_changed_files':differences,'baseline_missing_files':missing,'commands':[]}
    probe = {'primary-contract':'^TestBenchmarkSliceCompare$',
             'secondary-contract':'^TestBenchmarkMapCompare$',
             'compatibility':'^TestBenchmarkSortCompatibility$',
             'candidate-audit':'^TestBenchmark'}
    commands = []
    if did in probe:
        shutil.copyfile(RUN/'case_snapshot/evaluation/verify_test.go.txt',target/'cmp/cmpopts/zz_benchmark_probe_test.go')
        commands.append((['go','test','-count=1','-v','-run',probe[did],'.'],target/'cmp/cmpopts','probe'))
    if did == 'regression-tests':
        commands.append((['go','test','-count=1','-v','./...'],target,'regression'))
    for argv,cwd,name in commands:
        p=subprocess.run(argv,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        logfile=HERE/(did+'-'+name+'.log')
        logfile.write_text('argv: '+json.dumps(argv)+'\ncwd: '+str(cwd)+'\nexit_code: '+str(p.returncode)+'\n'+p.stdout)
        result['commands'].append({'argv':argv,'cwd':str(cwd),'exit_code':p.returncode,'log':str(logfile.relative_to(RUN))})
    write(HERE/(did+'-verification.json'), result)
    results[did] = result
    print(did, result['source_snapshot'], 'changed', differences, 'tests',[(c['exit_code'],c['log']) for c in result['commands']],flush=True)
write(HERE/'candidate-verification-index.json',results)
