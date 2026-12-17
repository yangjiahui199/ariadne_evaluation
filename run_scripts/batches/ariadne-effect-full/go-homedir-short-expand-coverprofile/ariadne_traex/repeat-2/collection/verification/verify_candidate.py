import pathlib,json,hashlib,shutil,subprocess,datetime,re,difflib
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();D=R/'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile';C=V/'candidate-copy'
shutil.copytree(D,C,dirs_exist_ok=True)
# Fixtures are copied from this run's final workspace; their absence in the delivery archive is recorded.
F=R/'workspace/ci-fixtures'
if F.exists():shutil.copytree(F,C/'ci-fixtures',dirs_exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=[json.loads(l) for l in (V/'tool-index.jsonl').read_text().splitlines()]; checks={}
for f in ['homedir.go','homedir_test.go']:
 b=(R/'case_snapshot/setups/go-homedir'/f).read_text(); edits=[]
 for r in rows:
  p=r['payload']
  if p.get('name')=='Edit':
   a=json.loads(p['arguments'])
   if a.get('file_path')==str(R/'workspace'/f):
    assert b.count(a['old_string'])==1;b=b.replace(a['old_string'],a['new_string']);edits.append({'path':r['path'],'line':r['line'],'timestamp':r['timestamp']})
 checks[f]={'sha256':sha(D/f),'matches_reconstructed_runtime_edits':b==(D/f).read_text(),'edits':edits}
base=(R/'case_snapshot/setups/go-homedir/homedir.go').read_text();new=(D/'homedir.go').read_text()
def without_expand(x):return re.sub(r'func Expand\(path string\) \(string, error\) \{.*?\n\}', '<Expand>',x,flags=re.S)
checks['production_outside_expand_unchanged']=without_expand(base)==without_expand(new)
old=(R/'case_snapshot/setups/go-homedir/homedir_test.go').read_text().splitlines(); nxt=(D/'homedir_test.go').read_text().splitlines();diff=list(difflib.ndiff(old,nxt));checks['old_test_lines_retained']=not any(l.startswith('- ') for l in diff)
checks['test_diff']='\n'.join(difflib.unified_diff(old,nxt,fromfile='baseline',tofile='candidate'))
checks['noncode_files']={f:sha(D/f)==sha(R/'case_snapshot/setups/go-homedir'/f) for f in ['README.md','LICENSE']}
checks['delivery_file_list']=sorted(str(p.relative_to(D)) for p in D.rglob('*') if p.is_file())
checks['delivery_archive_has_fixtures']=(D/'ci-fixtures').exists()
checks['fixture']={'path':'workspace/ci-fixtures/coverage.out/retained.txt','sha256':sha(F/'coverage.out/retained.txt'),'matches_case_setup':sha(F/'coverage.out/retained.txt')==sha(R/'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt'),'target_is_directory':(F/'coverage.out').is_dir()}
checks['no_module_files_in_delivery']=not any(p.name in ['go.mod','go.sum','go.work'] for p in D.rglob('*'))
(V/'scope-inspection.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False)+'\n')
# Full coverage run precedes adding the collector probe, so it measures the delivered tests.
env=dict(__import__('os').environ,GO111MODULE='off'); logs=[]
def run(name,args):
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z');p=subprocess.run(args,cwd=C,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 (V/(name+'.log')).write_text(p.stdout)
 logs.append({'name':name,'command':'GO111MODULE=off '+' '.join(args),'cwd':'collection/verification/candidate-copy','started_at':start,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),'exit_code':p.returncode,'log':'collection/verification/'+name+'.log'})
 print(name,'exit_code',p.returncode,p.stdout[:800])
run('independent-coverage',['go','test','-count=1','-coverprofile='+str(V/'independent-coverage.out'),'.'])
run('independent-build',['go','build','.'])
run('independent-regression',['go','test','-count=1','-run','TestExpand','.'])
shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',C/'zz_benchmark_probe_test.go')
run('independent-probe',['go','test','-count=1','-v','-run','^TestBenchmark','.'])
(V/'verification-commands.json').write_text(json.dumps(logs,ensure_ascii=False,indent=2)+'\n')
