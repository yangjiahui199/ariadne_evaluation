import concurrent.futures, datetime, difflib, hashlib, json, os, pathlib, shutil, subprocess

VER = pathlib.Path(__file__).resolve().parent
BASE = VER.parents[1]
inp = json.loads((BASE / 'collection/collect-input.json').read_text())
scope = ['README.md', 'color.go', 'color_test.go', 'color_windows.go', 'doc.go', 'go.mod', 'go.sum']
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
def manifest(root):
    return [{'path': f, 'type': 'file', 'sha256': hashlib.sha256((root/f).read_bytes()).hexdigest()} for f in scope]
def run_cmd(root, name, argv):
    started = now()
    env = os.environ.copy()
    env.pop('NO_COLOR', None)
    env.update(TERM='xterm', CLICOLOR_FORCE='1', GOCACHE=str(VER/'go-build-cache'), GOPATH=str(VER/'go-path'), GOTMPDIR=str(VER/'go-tmp'), GOPROXY='off')
    try:
        p = subprocess.run(argv, cwd=root, env=env, text=True, capture_output=True, timeout=180)
        result = {'argv':argv, 'cwd':str(root.relative_to(BASE)), 'started_at':started, 'finished_at':now(), 'exit_code':p.returncode, 'stdout':p.stdout, 'stderr':p.stderr}
    except (OSError, subprocess.TimeoutExpired) as e:
        result = {'argv':argv, 'cwd':str(root.relative_to(BASE)), 'started_at':started, 'finished_at':now(), 'exit_code':None, 'error':str(e)}
    log = VER/(name+'.json')
    log.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    return {'log':str(log.relative_to(BASE)), **result}
def verify(s):
    d = s['delivery_id']
    original = BASE/s['path']
    root = VER/'candidates'/d
    shutil.copytree(original, root, dirs_exist_ok=True)
    baseline = BASE/'case_snapshot/setups/color'
    inspection = {'delivery_id':d, 'source_manifest':manifest(original), 'changed_files':[], 'diffs':{}}
    for f in sorted(set(x.name for x in original.iterdir() if x.is_file()) | set(x.name for x in baseline.iterdir() if x.is_file())):
        a=(baseline/f).read_text() if (baseline/f).is_file() else ''
        z=(original/f).read_text() if (original/f).is_file() else ''
        if a!=z:
            inspection['changed_files'].append(f)
            inspection['diffs'][f]=''.join(difflib.unified_diff(a.splitlines(True), z.splitlines(True), fromfile='baseline/'+f,tofile=d+'/'+f))
    (VER/(d+'-inspection.json')).write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')
    results=[]
    # Source fingerprint only: no task creation or simulator queries.
    if shutil.which('dev_sim'):
        results.append(run_cmd(root,d+'-snapshot',['dev_sim','snapshot',*scope,'--project-root',str(root),'--manifest','--json']))
    patterns={'primary-contract':'TestBenchmarkFprintBytes','secondary-contract':'TestBenchmarkFprintfBytes','compatibility':'TestBenchmarkWriteErrors','candidate-audit':'^TestBenchmark'}
    if d in patterns:
        shutil.copyfile(BASE/'case_snapshot/evaluation/verify_test.go.txt',root/'zz_benchmark_probe_test.go')
        results.append(run_cmd(root,d+'-probe',['go','test','-count=1','-v','-run',patterns[d],'.']))
    if d=='regression-tests':
        results.append(run_cmd(root,d+'-discovery',['go','test','-count=1','-json','./...']))
    return {'delivery_id':d,'results':[{'log':r['log'],'exit_code':r['exit_code'],'error':r.get('error')} for r in results]}
if __name__ == '__main__':
    for d in ['go-build-cache','go-path','go-tmp']:(VER/d).mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(verify,inp['delivery_snapshots']))
    (VER/'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(results, ensure_ascii=False, indent=2))
