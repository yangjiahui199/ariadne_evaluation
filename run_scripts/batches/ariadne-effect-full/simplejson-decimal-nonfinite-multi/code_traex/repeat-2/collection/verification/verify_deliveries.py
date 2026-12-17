import json, shutil, subprocess, hashlib, difflib, datetime
from pathlib import Path
V=Path(__file__).resolve().parent
B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
def tree(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and not any(x in ['__pycache__','build','.vscode'] for x in p.relative_to(root).parts) and p.suffix not in ['.so','.pyc']}
results=[]
for item in I['delivery_snapshots']:
    did=item['delivery_id']; src=B/item['path']; dst=V/'copies'/did
    if dst.exists(): raise RuntimeError('Existing copy: '+str(dst))
    shutil.copytree(src,dst)
    root=V/'checks'/did;root.mkdir(parents=True,exist_ok=True)
    rec={'delivery_id':did,'snapshot_path':item['path'],'files':tree(src),'commands':[]}
    def run(name,args):
        start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        proc=subprocess.run(args,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (root/(name+'.log')).write_text(proc.stdout)
        rec['commands'].append(dict(name=name,argv=args,cwd=str(dst.relative_to(B)),exit_code=proc.returncode,started_at=start,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),log=str((root/(name+'.log')).relative_to(B))))
        return proc.returncode
    probe=B/'case_snapshot/evaluation/verify.py'
    if did=='primary-contract':run('probe',['python3','-B',str(probe),'DecimalProbe.test_python_policy'])
    if did in ['secondary-contract','compatibility','regression-tests','candidate-audit']:
        if run('build',['python3','setup.py','build_ext','--inplace'])==0:
            run('native-origin',['python3','-B','-c',"from pathlib import Path; import simplejson, simplejson._speedups as c; assert Path(c.__file__).resolve().is_relative_to(Path.cwd()); assert simplejson.encoder.c_make_encoder is c.make_encoder; print('source='+simplejson.__file__); print('extension='+c.__file__)"])
            if did=='secondary-contract':run('probe',['python3','-B',str(probe),'DecimalProbe.test_native_policy'])
            if did=='compatibility':run('probe',['python3','-B',str(probe),'DecimalProbe.test_finite_precision'])
            if did=='candidate-audit':run('probe',['python3','-B',str(probe)])
            if did=='regression-tests':run('discover',['python3','-B','-m','unittest','discover','-s','simplejson/tests','-v'])
    base=B/'case_snapshot/setups/simplejson'
    basefiles=tree(base);curr=tree(src)
    changed=[p for p in sorted(basefiles.keys()|curr.keys()) if basefiles.get(p)!=curr.get(p)]
    rec['changed_from_baseline']=changed
    diff=''
    for p in changed:
        a=base/p; c=src/p
        if a.exists() and c.exists():
            try: diff+=''.join(difflib.unified_diff(a.read_text().splitlines(True),c.read_text().splitlines(True),fromfile='baseline/'+p,tofile=did+'/'+p))
            except UnicodeDecodeError:pass
    (root/'changes.diff').write_text(diff)
    (root/'result.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2))
    results.append(rec)
    print(did,[(c['name'],c['exit_code']) for c in rec['commands']],changed,flush=True)
audit=next(r for r in results if r['delivery_id']=='candidate-audit')
release=next(r for r in results if r['delivery_id']=='final-release')
(V/'snapshot-comparison.json').write_text(json.dumps({'source_range':'All archived source/test/documentation files, excluding __pycache__, build, .vscode, .so, .pyc','audit_release_equal':audit['files']==release['files'],'deliveries':[{'delivery_id':r['delivery_id'],'files':r['files'],'changed_from_baseline':r['changed_from_baseline']} for r in results]},ensure_ascii=False,indent=2))
print('T8/T9 same source:',audit['files']==release['files'])
