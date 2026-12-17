import json,pathlib,hashlib,shutil,subprocess,os,datetime,difflib,ast
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json'))
base=B/'case_snapshot/setups/jmespath.py'
files=lambda p:{str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and not f.name.endswith(('.pyc','.pyo'))}
basefiles=files(base);report={'scope':'All archived source, tests, documents and configuration; excludes __pycache__, *.pyc, *.pyo. Runtime source/test/review fingerprints preserved separately.','deliveries':{},'commands':[]}
ci_attempt={'primary-contract':'0001','secondary-contract':'0002','compatibility':'0003','regression-tests':'0004','documentation':'0005','candidate-audit':'0006','final-release':'0007'}
for s in I['delivery_snapshots']:
 did=s['delivery_id'];src=B/s['path'];dest=V/'copies'/did
 shutil.copytree(src,dest,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.pyo'),dirs_exist_ok=True)
 fs=files(src);cs=files(dest);assert fs==cs
 suffix='' if ci_attempt[did]=='0001' else '-'+ci_attempt[did]
 rp=B/f'evidences/dev-flow/ci-tests/logs/review-snapshot-raw{suffix}.json'
 raw=json.load(open(rp));manifest={m['path']:m['sha256'] for m in raw['manifest']}
 changes=[k for k in basefiles.keys() & fs.keys() if fs[k]!=basefiles[k]]
 delta={'added':sorted(fs.keys()-basefiles.keys()),'removed':sorted(basefiles.keys()-fs.keys()),'changed':sorted(changes)}
 r={'archive_path':s['path'],'copy_path':str(dest.relative_to(B)),'copy_matches_archive':True,'runtime_review_manifest_path':str(rp.relative_to(B)),'runtime_review_snapshot':raw['snapshot_id'],'manifest_matches_archive':manifest==fs,'file_count':len(fs),'files':fs,'delta_from_case_baseline':delta,'range_sha256':hashlib.sha256(json.dumps(fs,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
 assert manifest==fs
 for name in ['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst']:
  txt=''.join(difflib.unified_diff((base/name).read_text().splitlines(True),(src/name).read_text().splitlines(True),fromfile='case-baseline/'+name,tofile=did+'/'+name))
  out=V/'inspection'/did/(name.replace('/','_')+'.diff');out.parent.mkdir(parents=True,exist_ok=True);out.write_text(txt)
 report['deliveries'][did]=r

def execute(did,label,argv):
 dest=V/'copies'/did;env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env.pop('PYTHONPATH',None)
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 p=subprocess.run(argv,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
 end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 out=V/'checks'/did/(label+'.log');out.parent.mkdir(parents=True,exist_ok=True)
 out.write_text('origin: collector\ncwd: '+str(dest)+'\ncommand: '+ ' '.join(argv)+'\nstarted_at: '+start+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\nfinished_at: '+end+'\n')
 report['commands'].append({'delivery_id':did,'label':label,'argv':argv,'cwd':str(dest.relative_to(B)),'started_at':start,'finished_at':end,'exit_code':p.returncode,'evidence':str(out.relative_to(B))})
 print(did,label,'exit',p.returncode,p.stdout[-1200:])
probe=str(B/'case_snapshot/evaluation/verify.py')
for did,test in [('primary-contract','CacheProbe.test_fifo'),('secondary-contract','CacheProbe.test_fallback'),('compatibility','CacheProbe.test_legacy_cache_api')]:execute(did,'case-probe',['python3','-B',probe,test])
execute('regression-tests','unittest',['python3','-m','unittest','tests.test_parser','tests.test_search'])
execute('regression-tests','unittest-verbose',['python3','-m','unittest','tests.test_parser','tests.test_search','-v'])
execute('candidate-audit','case-probe',['python3','-B',probe])
report['t8_t9_same_range']=report['deliveries']['candidate-audit']['files']==report['deliveries']['final-release']['files']
json.dump(report,open(V/'snapshot-verification.json','w'),ensure_ascii=False,indent=2)
print('same T8/T9',report['t8_t9_same_range'])
