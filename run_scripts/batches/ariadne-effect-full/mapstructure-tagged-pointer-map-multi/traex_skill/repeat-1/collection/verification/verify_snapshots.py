import pathlib, json, hashlib, difflib, shutil, subprocess, os, datetime

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B / 'collection/collect-input.json').read_text())
baseline = B / 'case_snapshot/setups/mapstructure'
def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}
original = manifest(baseline)
report = {'baseline_manifest': original, 'deliveries': {}}
for snap in inp['delivery_snapshots']:
    did = snap['delivery_id']
    src = B / snap['path']
    man = manifest(src)
    changes = [p for p in sorted(set(man) | set(original)) if man.get(p) != original.get(p)]
    diffs = []
    for p in changes:
        old = (baseline / p).read_text() if (baseline / p).is_file() else ''
        new = (src / p).read_text() if (src / p).is_file() else ''
        diffs.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                        fromfile='baseline/' + p, tofile=did + '/' + p))
    (V / (did + '.diff')).write_text(''.join(diffs))
    report['deliveries'][did] = {'manifest': man, 'changed_files': changes,
        'snapshot_at': snap['snapshot_at'], 'archive_tree_sha256': snap['archive_tree_sha256']}
report['t8_t9_source_equal'] = report['deliveries']['candidate-audit']['manifest'] == report['deliveries']['final-release']['manifest']
runtime = json.loads((B/'evidences/dev-flow/prepare/candidate-snapshot.json').read_text())
report['runtime_candidate_manifest_matches'] = {e['path']: e['sha256'] for e in runtime['manifest']} == report['deliveries']['final-release']['manifest']
(V / 'snapshot-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
env = dict(os.environ, GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'), GOPROXY='off', GOTOOLCHAIN='local')
commands = {
 'primary-contract': ['go','test','-count=1','-v','-run','TestBenchmarkTaggedPointer','.'],
 'secondary-contract': ['go','test','-count=1','-v','-run','TestBenchmarkSquashAndTag','.'],
 'compatibility': ['go','test','-count=1','-v','-run','TestBenchmarkLeafAndReverse','.'],
 'regression-tests': ['go','test','-count=1','-v','./...'],
 'candidate-audit': ['go','test','-count=1','-v','-run','^TestBenchmark','.'],
}
tests = {}
for did, command in commands.items():
    dst = V / 'copies' / did
    shutil.copytree(B/'evidences/delivery-snapshots'/did, dst)
    if did != 'regression-tests':
        shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', dst/'zz_benchmark_probe_test.go')
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    result = subprocess.run(command, cwd=dst, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ended = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(did+'.stdout')).write_text(result.stdout)
    (V/(did+'.stderr')).write_text(result.stderr)
    (V/(did+'.exit')).write_text(str(result.returncode)+'\n')
    tests[did] = {'command': command, 'cwd': str(dst.relative_to(B)), 'started_at': started, 'finished_at': ended, 'exit_code': result.returncode}
    print(did, 'exit_code', result.returncode, flush=True)
(V/'independent-tests.json').write_text(json.dumps(tests, ensure_ascii=False, indent=2)+'\n')
