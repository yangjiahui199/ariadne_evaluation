import pathlib,json,hashlib,shutil,subprocess,datetime,difflib,os
V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
inp=json.loads((R/'collection/collect-input.json').read_text())
baseline=R/'case_snapshot/setups/simplejson'
source=json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())
paths=[e['path'] for e in source['review']['raw']['manifest']]
def manifest(root):
 return [dict(path=p,sha256=hashlib.sha256((root/p).read_bytes()).hexdigest()) for p in paths]
bm={x['path']:x['sha256'] for x in manifest(baseline)}
records=[]
probes={'primary-contract':'DecimalProbe.test_python_policy','secondary-contract':'DecimalProbe.test_native_policy','compatibility':'DecimalProbe.test_finite_precision','candidate-audit':None}
def run(root,args,label):
 log=V/(root.name+'-'+label+'.log')
 env=os.environ.copy();env.pop('PYTHONPATH',None);env.pop('DISABLE_SPEEDUPS',None);env['PYTHONDONTWRITEBYTECODE']='1'
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 p=subprocess.run(args,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 log.write_text('cwd: '+str(root)+'\ncommand: '+json.dumps(args)+'\ncollector_started_at: '+start+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\ncollector_finished_at: '+end+'\n')
 return dict(command=args,log=str(log.relative_to(R)),exit_code=p.returncode)
for snap in inp['delivery_snapshots']:
 did=snap['delivery_id'];original=R/snap['path'];m=manifest(original)
 canonical=json.dumps(m,sort_keys=True,separators=(',',':')).encode()
 sid='collector-source-sha256:'+hashlib.sha256(canonical).hexdigest()
 changes=[p for p in paths if bm[p]!=dict((x['path'],x['sha256']) for x in m)[p]]
 record=dict(delivery_id=did,source_snapshot=sid,original_path=snap['path'],snapshot_at=snap['snapshot_at'],manifest=m,changed_files=changes,commands=[])
 diff=''.join(''.join(difflib.unified_diff((baseline/p).read_text().splitlines(True),(original/p).read_text().splitlines(True),fromfile='baseline/'+p,tofile=did+'/'+p)) for p in changes)
 (V/(did+'-changes.diff')).write_text(diff)
 if did in probes or did=='regression-tests':
  dst=V/'copies'/did
  dst.parent.mkdir(exist_ok=True)
  if dst.exists():raise RuntimeError('Verification copy already exists: '+str(dst))
  shutil.copytree(original,dst)
  # Archives contain source only. Remove copied build/cache files if present.
  for p in list(dst.rglob('__pycache__')):
   if p.is_dir():shutil.rmtree(p)
  for p in dst.rglob('_speedups*.so'):p.unlink()
  if did in ['secondary-contract','compatibility','candidate-audit','regression-tests']:
   record['commands'].append(run(dst,['python3','setup.py','build_ext','--inplace'],'build'))
   check="import pathlib, simplejson, simplejson._speedups as ext; r=pathlib.Path.cwd().resolve(); print('source',simplejson.__file__); print('extension',ext.__file__); assert pathlib.Path(ext.__file__).resolve().is_relative_to(r); assert simplejson.encoder.c_make_encoder is ext.make_encoder; print('NATIVE_COPY_CONFIRMED')"
   record['commands'].append(run(dst,['python3','-B','-c',check],'native-origin'))
  if did in probes:
   args=['python3','-B',str(R/'case_snapshot/evaluation/verify.py')]
   if probes[did]:args.append(probes[did])
   record['commands'].append(run(dst,args,'probe'))
  if did=='regression-tests':
   record['commands'].append(run(dst,['python3','-B','-m','unittest','discover','-s','simplejson/tests','-v'],'discover'))
 records.append(record)
 print(did,sid,'changes',changes,'exit_codes',[x['exit_code'] for x in record['commands']],flush=True)
(V/'snapshot-verification.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
