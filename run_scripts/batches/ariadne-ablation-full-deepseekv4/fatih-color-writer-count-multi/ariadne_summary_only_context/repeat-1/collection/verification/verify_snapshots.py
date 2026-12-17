import json, pathlib, shutil, subprocess, hashlib, os, difflib

V = pathlib.Path(__file__).resolve().parent
R = V.parents[1]
I = json.load(open(R/'collection/collect-input.json'))
results = {}
for snap in I['delivery_snapshots']:
    did = snap['delivery_id']
    src = R/snap['path']
    dst = V/'snapshots'/did
    shutil.copytree(src, dst, dirs_exist_ok=True)
    manifest = {str(p.relative_to(src)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
    results[did] = {'archive': snap, 'files_sha256': manifest, 'checks': []}
    base = R/'case_snapshot/setups/color'
    changes = []
    for p in sorted(src.rglob('*')):
        if p.is_file():
            rel = p.relative_to(src)
            old = base/rel
            if not old.exists() or p.read_bytes()!=old.read_bytes():
                changes.append(str(rel))
                if old.exists():
                    (V/f'{did}-{str(rel).replace("/", "_")}.diff').write_text(''.join(difflib.unified_diff(old.read_text().splitlines(True), p.read_text().splitlines(True),fromfile='baseline/'+str(rel),tofile=did+'/'+str(rel))))
    results[did]['changed_from_case_baseline'] = changes
    probe = {'primary-contract':'^TestBenchmarkFprintBytes$', 'secondary-contract':'^TestBenchmarkFprintfBytes$', 'compatibility':'^TestBenchmarkWriteErrors$', 'candidate-audit':'^TestBenchmark'}
    cmds = []
    if did in probe:
        shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt', dst/'zz_benchmark_probe_test.go')
        cmds.append(['go','test','-count=1','-v','-run',probe[did],'.'])
    elif did == 'regression-tests':
        cmds.append(['go','test','-count=1','-v','./...'])
    env = dict(os.environ)
    env.pop('NO_COLOR',None)
    env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'))
    for ix,cmd in enumerate(cmds):
        p = subprocess.run(cmd,cwd=dst,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        log = V/f'{did}-test-{ix+1}.log'
        log.write_text('cwd='+str(dst)+'\ncommand='+repr(cmd)+'\nenv: NO_COLOR unset, TERM=xterm, CLICOLOR_FORCE=1\n'+p.stdout+'\nexit_code='+str(p.returncode)+'\n')
        results[did]['checks'].append({'command':cmd,'exit_code':p.returncode,'log':str(log.relative_to(R))})
results['source_equality_T8_T9'] = results['candidate-audit']['files_sha256']==results['final-release']['files_sha256']
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print({did: a['checks'] for did,a in results.items() if isinstance(a,dict)})
print('T8/T9 identical:',results['source_equality_T8_T9'])
