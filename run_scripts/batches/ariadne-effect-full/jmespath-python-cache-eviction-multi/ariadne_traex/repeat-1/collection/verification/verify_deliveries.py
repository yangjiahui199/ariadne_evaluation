import pathlib,json,hashlib,shutil,subprocess,os,datetime,difflib
V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
inp=json.load(open(B/'collection/collect-input.json'))
baseline=B/'case_snapshot/setups/jmespath.py'
def excluded(p):
    return any(x in {'.git','.ariadne','.trae','.claude','.codex','.dev_sim_data','artifacts','__pycache__','.pytest_cache','.venv','venv','build','dist'} for x in p.parts) or p.suffix in {'.pyc','.pyo'} or p.name in {'.coverage'}
def manifest(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and not excluded(p.relative_to(root))}
def digest(m):return hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
probes={'primary-contract':['CacheProbe.test_fifo'],'secondary-contract':['CacheProbe.test_fallback'],'compatibility':['CacheProbe.test_legacy_cache_api'],'candidate-audit':[]}
result={}; original=manifest(baseline)
for s in inp['delivery_snapshots']:
    d=s['delivery_id']; src=B/s['path']; dst=V/'copies'/d
    shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.pyo','.coverage'))
    m=manifest(src); identity='collector-source-sha256:'+digest(m)
    changes=sorted(k for k in set(original)|set(m) if original.get(k)!=m.get(k))
    logs=V/'logs'/d;logs.mkdir(parents=True,exist_ok=True)
    diff=''
    for k in changes:
        try:diff+=''.join(difflib.unified_diff((baseline/k).read_text().splitlines(True),(src/k).read_text().splitlines(True),fromfile='baseline/'+k,tofile=d+'/'+k))
        except (UnicodeError,FileNotFoundError):pass
    (logs/'source.diff').write_text(diff)
    rec={'source_snapshot':identity,'archive':s,'manifest':m,'changed_files':changes,'tests':[]}
    def run(cmd,label):
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONPATH':str(dst)}
        start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        p=subprocess.run(cmd,cwd=dst,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        path=logs/(label+'.log');path.write_text('COMMAND '+json.dumps(cmd)+'\nCWD '+str(dst)+'\nCOLLECTOR_STARTED '+start+'\n'+p.stdout+'\nEXIT_CODE '+str(p.returncode)+'\n')
        rec['tests'].append({'label':label,'command':cmd,'exit_code':p.returncode,'path':str(path.relative_to(B))})
        print(d,label,p.returncode)
    if d in probes:run(['python3','-B',str(B/'case_snapshot/evaluation/verify.py'),*probes[d]],'probe')
    if d in {'regression-tests','candidate-audit'}:
        run(['python3','-B','-m','unittest','-v','tests.test_parser','tests.test_search'],'unittest-discovery')
    result[d]=rec
(V/'snapshot_verification.json').write_text(json.dumps({'identity_method':'SHA256 of canonical UTF-8 JSON sorted map of relative source/test/documentation file paths to SHA256; excludes runtime, caches, test environments, compiled outputs and reports. Collector identity of archived candidate, not a runtime snapshot claim.','baseline_manifest':original,'deliveries':result,'t8_t9_equal':result['candidate-audit']['manifest']==result['final-release']['manifest']},ensure_ascii=False,indent=2))
print('T8/T9 equal',result['candidate-audit']['manifest']==result['final-release']['manifest'])
print('changes', {d:r['changed_files'] for d,r in result.items()})
